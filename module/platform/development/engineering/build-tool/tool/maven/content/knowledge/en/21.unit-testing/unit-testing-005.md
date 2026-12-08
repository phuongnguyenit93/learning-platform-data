# includes, excludes, Tags, or Framework Test Groups in Maven

In a Java project, there may be hundreds of tests: fast tests run while editing code, edge-case tests, slow tests, tests requiring a database, and integration tests. Running all of them on every `mvn test` can make the feedback loop too slow. Yet removing tests by renaming files or adding `@Disabled` everywhere easily hides real bugs.

**Maven Surefire Plugin** lets you select tests by **class name or class path** using `includes`, `excludes`, and `-Dtest`. Meanwhile, **JUnit Jupiter (JUnit 5), JUnit 4, and TestNG** let you label tests with **tags/categories/groups** and filter them via `groups` and `excludedGroups`. These are **two distinct filtering layers**, sometimes combined within the same build:

1. **Maven/Surefire layer:** decides which test classes are within the scan/execution scope.
2. **Framework/provider layer:** decides which tests/methods with specific tags, categories, or groups are executed inside those selected classes.

A class removed by `excludes` typically does not reach the framework for test discovery; adding `@Tag("fast")` to that class will not rescue it from `excludes`. Conversely, a class matching `includes` whose methods are all filtered out by tag filters may execute zero methods.

This lesson uses Maven 3.9.x, Java 17+, Maven Surefire Plugin 3.5.2, Maven Failsafe Plugin 3.5.2, and JUnit Jupiter 5.11.0 in the main example. From Surefire 3.6.0 onward, Apache Maven unified execution through JUnit Platform; therefore always read documentation for the **exact plugin version in use** when combining multiple frameworks.

## 1. Distinguishing class patterns, tags, and groups

| Mechanism | Deciding tool | Primary unit | Example | Scope |
| --- | --- | --- | --- | --- |
| `<includes>` | Surefire/Failsafe | Compiled test class name | `**/*Test.java` | Selects classes to scan |
| `<excludes>` | Surefire/Failsafe | Compiled test class name | `**/*ExperimentalTest.java` | Removes classes from scan set |
| `-Dtest=...` | Surefire | Specific class or method | `-Dtest=PriceFastTest` | Selects tests to run in a single invocation |
| JUnit 5 `@Tag` | JUnit Platform/Jupiter | Class or method | `@Tag("fast")` | Metadata; does not skip tests by itself |
| JUnit 4 `@Category` | JUnit 4/Vintage provider | Class or method | `@Category(Fast.class)` | Class/interface-based category |
| TestNG `groups` | TestNG | Method or class | `@Test(groups="smoke")` | Framework group |
| Surefire `groups` | Surefire forwarded to provider | Tag/category/group | `<groups>fast</groups>` | Keeps tests with matching labels |
| Surefire `excludedGroups` | Surefire forwarded to provider | Tag/category/group | `<excludedGroups>slow</excludedGroups>` | Removes tests with matching labels |

**Do not equate `<include>` with `@Tag`.** `<include>**/*FastTest.java</include>` checks **class names**; `@Tag("fast")` checks framework metadata. A class named `ShippingTest` can still run in the `fast` group if annotated with `@Tag("fast")`.

Likewise, do not equate **Maven profiles** (`-Psmoke`) with **test tags** (`-Dgroups=smoke`). A profile activates a set of POM configurations; a tag is a framework attribute on tests. A profile can configure `<groups>smoke</groups>`, but the two mechanisms are not automatically the same.

## 2. Surefire and Failsafe: which plugin to use?

### 2.1. Maven Surefire for unit tests

For a `packaging=jar` project, the `surefire:test` goal is typically invoked by the lifecycle in the `test` phase. Java test files under `src/test/java` are compiled into `target/test-classes` before Surefire discovers tests.

```text
src/test/java
  |
  +-- maven-compiler-plugin:testCompile
          |
          v
target/test-classes
  |
  +-- maven-surefire-plugin:test
          |
          +-- includes / excludes / -Dtest  (class filtering)
          |
          +-- JUnit/TestNG provider          (tag/group filtering, runs methods)
          |
          v
target/surefire-reports
```

A pattern like `**/*Test.java` is written in Surefire configuration, while actual scanning inspects **compiled class files**, rather than invoking `javac` per filename independently.

### 2.2. Maven Failsafe for integration tests

Maven Failsafe Plugin typically executes goals `integration-test` and `verify` in the corresponding lifecycle phases. Failsafe's default names target integration test classes:

- `**/IT*.java`
- `**/*IT.java`
- `**/*ITCase.java`

Use `mvn verify` to run both `failsafe:integration-test` and `failsafe:verify`. **Do not stop at `mvn integration-test` and conclude integration tests passed**, because Failsafe defers test failure reporting until the `verify` goal so post-integration teardown/cleanup can complete.

Surefire and Failsafe maintain separate `includes/excludes/groups/excludedGroups` settings; they do not automatically split the test set merely by declaring both plugins in the POM. Design clear naming conventions — `*Test.java` for unit tests and `*IT.java` for integration tests — and verify the reports.

## 3. Maven Surefire's default includes

According to Apache Maven Surefire documentation, if **no custom `includes` are configured**, the plugin defaults to class names matching:

| Pattern | Matching example |
| --- | --- |
| `**/Test*.java` | `TestPrice.java` |
| `**/*Test.java` | `PriceTest.java` |
| `**/*Tests.java` | `PriceTests.java` |
| `**/*TestCase.java` | `PriceTestCase.java` |

`**/` covers packages/subdirectories. `*` is a wildcard (not a regex). For instance, `PriceSpec.java` **does not automatically match** the four default patterns unless the plugin has an added include rule.

Notes:

- A test class may be selected yet **the framework still needs a compatible test engine/provider** and valid test methods.
- Surefire excludes **nested classes** by default, while JUnit Jupiter discovers `@Nested` via the outer class. Do not assume all inner classes are selected like top-level test classes.
- Files in `src/test/java` that fail to compile into valid classes can fail the build during `testCompile` before Surefire filtering runs.
- `mvn test` must also resolve the Surefire plugin, JUnit/TestNG dependencies, and related build plugins.

### 3.1. Configuring custom includes

Example **Surefire configuration snippet** (placed inside `<build><plugins>` in the POM):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <includes>
            <include>**/*Test.java</include>
            <include>**/*Tests.java</include>
        </includes>
    </configuration>
</plugin>
```

When you declare `includes`, you explicitly take over the pattern list **instead of relying on all default patterns**. A class `TestPrice.java` that matches the defaults does not match the two custom patterns above and may no longer be selected. This is a common trap when a team adds a new include rule and accidentally drops classes following older conventions.

**Recommendation:** name tests consistently and only customize `includes` when genuinely necessary. Compare test counts in reports before and after changes.

## 4. excludes: dropping class names, not deleting or disabling tests

`<excludes>` lists classes to omit from scanning:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <includes>
            <include>**/*Test.java</include>
        </includes>
        <excludes>
            <exclude>**/*ExperimentalTest.java</exclude>
            <exclude>**/*IntegrationTest.java</exclude>
        </excludes>
    </configuration>
</plugin>
```

With this configuration:

- `InvoiceFastTest.java` can be selected by Surefire.
- `InvoiceExperimentalTest.java` matches `includes` but **is excluded by `excludes`**.
- `InvoiceIntegrationTest.java` is also excluded due to the `IntegrationTest` suffix.
- `InvoiceIT.java` does not match `includes`, so it stays out of this Surefire set (potentially handled by Failsafe).

These are **file/class name patterns**, not relative paths from `src/test/java` at Java runtime. Forward slashes `/` should be used in path expressions even on Windows, per Surefire documentation.

**Do not use `excludes` to hide chronically broken test code.** If a test needs external resources or should only run in CI, decide whether it belongs in integration-test or unit-test, apply tags/groups, and manage the environment properly. Any intentional exclude should have a documented reason and compensating coverage.

### 4.1. Excludes are not @Disabled

JUnit Jupiter `@Disabled` / JUnit 4 `@Ignore` mark tests as skipped at the framework level. `@Tag("slow")` **does not skip a test**; it is only a label requiring a filter to decide execution. `<excludes>` prevents Surefire from discovering the class altogether; test/skipped counts in reports differ from `@Disabled`.

Do not treat "Maven BUILD SUCCESS" as proof that tests ran. Check `Tests run`, reports, and the specific executed tests.

### 4.2. Multiple patterns, negation, and regex

Surefire also supports extended syntax, for example:

```xml
<includes>
    <include>**/*Test.java</include>
    <include>%regex[.*Fast.*.class]</include>
</includes>
```

This is an **illustrative configuration snippet**, unnecessary when simple suffixes suffice. With `%regex[...]`, the regex applies to class file names/paths; `.class` follows Surefire's specific regex matching rules, which may not behave identically to path regexes in `grep`. Surefire also supports comma-separated multi-patterns and `!` negation in certain include/`test` parameters, whereas `excludes` does not use `!` negation the same way.

**Do not swap `**/` wildcards for regex or attempt negation syntax inside `<exclude>` without checking plugin documentation.** For standard projects, suffix patterns like `**/*Test.java` and `**/*IT.java` are clearer.

## 5. Filtering a class or method from the command line with -Dtest

While debugging, you typically do not want to edit the POM each time:

```bash
# Run a single class
mvn -Dtest=InvoiceFastTest test

# Run a single method of that class (when supported by provider/version)
mvn -Dtest=InvoiceFastTest#addsAmounts test

# Select by wildcard in class name
mvn -Dtest=Invoice*Test test

# Select multiple classes
mvn -Dtest=InvoiceFastTest,InvoiceEdgeTest test
```

Depending on your shell, characters like `*`, `#`, or `,` may need quoting so they reach Maven intact, e.g., `-Dtest="InvoiceFastTest#addsAmounts"`.

**`-Dtest` is not a Maven profile.** It is a **Surefire user property** used to select tests for a single invocation. Per Surefire, specifying `test` can **override normal class-level include/exclude settings**. Therefore, a class dropped by `<excludes>` in default builds can still run when you explicitly pass `-Dtest=...`. Do not treat `excludes` as a security boundary or execution ban.

Keep another point in mind: `-Dtest` selects classes/methods, yet the provider can still apply framework filters such as JUnit 5 tags. If a build sets `-Dgroups=fast` while targeting a test that only has `@Tag("slow")`, zero tests may run or an error may occur depending on version/configuration.

### 5.1. When no classes match

Example:

```bash
mvn -Dtest=NonExistingTest test
```

Surefire normally reports **no tests selected for `-Dtest`** and can fail based on `failIfNoSpecifiedTests`. This is a safety mechanism: a typo in CI should not turn a pipeline into a false "test pass."

Separate the two settings:

- `failIfNoTests`: handles the case where no tests match during a normal run.
- `failIfNoSpecifiedTests`: handles the case where the user **specified tests via `-Dtest`** and none matched.

You can tune these in a multi-module CI reactor where some modules lack the selected test, but **do not set both to false across every project** merely to avoid red builds.

## 6. JUnit Jupiter: using @Tag and groups/excludedGroups

JUnit Jupiter (commonly called JUnit 5) allows tagging at the class or method level:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("fast")
class InvoiceFastTest {
    @Test
    void addsAmounts() {
        // real assertion provided in the complete example in Section 9
    }
}
```

This snippet **only illustrates the annotation**, not a standalone test file with assertions. A tag on a class is inherited by its test methods when the framework resolves effective tags; a tag on a method applies to that individual test.

To **run a tag** with Surefire, use the `groups` parameter:

```xml
<configuration>
    <groups>fast</groups>
</configuration>
```

To **exclude a tag**, use `excludedGroups`:

```xml
<configuration>
    <excludedGroups>slow</excludedGroups>
</configuration>
```

Maven Surefire passes these to the JUnit Platform provider. Do not look for a Surefire parameter named `<tags>` just because JUnit uses `@Tag`: for JUnit Platform, the documented configuration names are **`groups`** and **`excludedGroups`**.

### 6.1. Tag expressions

JUnit Platform supports logical expressions to select tests:

| Expression | Meaning |
| --- | --- |
| `fast` | Tests having tag `fast` |
| `fast | smoke` | Tests having at least one of the two tags |
| `fast & !db` | Has `fast` and does not have `db` |
| `(smoke | fast) & !integration` | Tag `smoke` or `fast`, and not `integration` |
| `!slow` | Does not have tag `slow` |

**XML must escape `&` as `&amp;`**:

```xml
<configuration>
    <groups>(fast | smoke) &amp; !integration</groups>
    <excludedGroups>db</excludedGroups>
</configuration>
```

Writing a literal `&` in XML text like `<groups>fast & !db</groups>` produces **invalid XML**, causing Maven to fail before running tests. Characters `|` and `!` can also be interpreted by the shell on the CLI; quote properly for Bash/PowerShell/CMD.

CLI execution examples:

```bash
mvn -Dgroups=fast test
mvn -DexcludedGroups=slow test
mvn -Dgroups="fast | smoke" test
```

For expressions containing `!` in interactive Bash, use appropriate quoting to avoid history expansion; in PowerShell and CMD, follow their respective quoting rules.

### 6.2. Good tagging conventions

Define a **small, meaningful set of tags**, such as:

- `fast`: fast units without external system dependencies;
- `slow`: CPU/I/O-heavy tests in CI;
- `db`: requires a prepared database;
- `smoke`: critical post-build sanity checks;
- `integration`: tests spanning multiple components;
- `flaky`: under active investigation, **not a tag for permanent skipping**.

A test may carry multiple tags. Classify tests by **actual behavior and dependencies**, rather than changing annotations merely to fit a pipeline.

JUnit tags have character/naming constraints: non-empty, no whitespace, and no reserved tag-expression syntax characters like `,`, `(`, `)`, `&`, `|`, `!`. Simple names like `fast`, `smoke`, and `db` are safe choices.

## 7. JUnit 4 Categories and TestNG Groups differ from JUnit 5 Tags

The Surefire configuration name `groups` is identical, yet its **meaning varies by framework**.

### 7.1. JUnit 4: @Category uses a class/interface type

JUnit 4.8+ supports `@Category`. Example:

```java
package vn.example.legacy;

import org.junit.Test;
import org.junit.experimental.categories.Category;

interface SlowTests {
}

public class LegacyReportTest {
    @Test
    @Category(SlowTests.class)
    public void runsSlowCheck() {
        org.junit.Assert.assertTrue(true);
    }
}
```

This is a **separate JUnit 4 snippet**, **not part of the complete JUnit Jupiter project in Section 9**. Running it in Maven requires declaring the JUnit 4 dependency and corresponding provider/JUnit Vintage (especially when mixed with JUnit Jupiter). `SlowTests` is an interface used as a category marker.

Example Surefire configuration:

```xml
<configuration>
    <groups>vn.example.legacy.SlowTests</groups>
</configuration>
```

**Do not use `<groups>slow</groups>` expecting it to match the JUnit 4 marker interface `SlowTests`.** JUnit 4 categories rely on type names (and can follow type inheritance), unlike JUnit 5's string tags.

With Surefire 3.6.0+, Apache Maven documentation notes that JUnit 4 runs via the JUnit Platform Vintage Engine; in older versions, provider mechanisms differ. Choose matching dependencies/engines when migrating legacy projects.

### 7.2. TestNG: @Test(groups=...)

TestNG provides groups via annotation:

```java
package vn.example.testng;

import org.testng.Assert;
import org.testng.annotations.Test;

public class ApiSmokeTest {
    @Test(groups = {"smoke", "api"})
    public void checkEndpointContract() {
        Assert.assertEquals(2 + 3, 5);
    }
}
```

This is a **standalone example file for projects with `org.testng:testng`**, not part of the JUnit Jupiter project in Section 9. The class still needs to be scanned by Surefire's class include patterns.

Configuration:

```xml
<configuration>
    <groups>smoke,api</groups>
    <excludedGroups>slow</excludedGroups>
</configuration>
```

For TestNG, group lists are typically comma-separated as shown. TestNG also supports group dependencies, suite XML files, and other framework conditions. When using `suiteXmlFiles`, the executed test set may follow the suite file and provider mechanics rather than class-name globs alone.

**Version warning:** Surefire releases newer than 3.6.0 unify execution around JUnit Platform; legacy TestNG projects using Surefire 3.5.2 or earlier use a different provider. Do not copy engine configurations from one version to another without testing.

### 7.3. Cross-framework comparison table

| Framework | Labeling | Label example | Surefire filter |
| --- | --- | --- | --- |
| JUnit Jupiter | `@Tag("fast")` | String `fast` | `groups=fast` |
| JUnit 4 | `@Category(Fast.class)` | Marker type `vn.example.Fast` | `groups=vn.example.Fast` |
| TestNG | `@Test(groups={"fast"})` | String `fast` | `groups=fast` |

When a project mixes JUnit 4, Jupiter, and TestNG, a single `groups` setting may not filter uniformly across providers/engines. Standardize pipelines around a primary framework or test engines separately, and verify the reports.

## 8. Filtering order and interacting configurations

Think in terms of **three questions**:

1. **Is this class within Surefire/Failsafe's scan set?** Check `includes`/`excludes`/test naming and `-Dtest`.
2. **Can the provider run this framework?** Check JUnit Jupiter engine, JUnit Vintage, and TestNG versions/dependencies.
3. **Does the method/class pass the tag/group filter?** Check `groups`, `excludedGroups`, annotations, and framework discovery.

Example:

| Class | Matches `**/*Test.java`? | JUnit tag | Result with `groups=fast` |
| --- | --- | --- | --- |
| `AmountFastTest` | Yes | `fast` | Selected |
| `AmountSlowTest` | Yes | `slow` | Dropped by tag filter |
| `AmountEdgeTest` | Yes | `edge` | Dropped by tag filter |
| `AmountExperimentalTest` | Yes, yet excluded by `*ExperimentalTest.java` | `fast` | **Never reaches provider**, unless selection is explicitly overridden |
| `AmountIT` | No | `fast` | Not a Surefire class in this config |

That is why "adding `@Tag("fast")` to `AmountIT`" does not make Surefire run it in the unit-test phase; its class name stays outside `includes`. Conversely, renaming `AmountIT` to `AmountFastTest` can pull it into the unit suite even if it needs a container/database, so **discipline in both naming and tagging** is required.

### 8.1. CLI parameters can affect other goals

`mvn -Dgroups=smoke verify` sets a **user property** for the entire Maven invocation. If a project configures both Surefire and Failsafe using parameters of the same name, the property can affect **both goals**, depending on plugin config and precedence. As a result, Failsafe might find zero matching integration tests if they are only tagged `integration`.

To avoid this in CI, use profiles or dedicated POM properties to control each plugin's test groups transparently. Then verify test counts in both `surefire-reports` and `failsafe-reports`.

### 8.2. Maven profiles do not replace tags

A profile can contain plugin configuration:

```xml
<profiles>
    <profile>
        <id>fast-tests</id>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.2</version>
                    <configuration>
                        <groups>fast</groups>
                    </configuration>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

This is a **snippet inside an existing POM**, not a standalone POM file. Running `mvn -Pfast-tests test` activates the profile and applies that Surefire config. Yet `-Pfast-tests` is still a **Maven profile ID**, not a `@Tag("fast-tests")` annotation.

If a default unit pipeline must run all tests, avoid complex `activeByDefault` profiles where enabling a CI profile unexpectedly turns off other configurations in the same POM.

## 9. Complete Java 17 example: seeing includes, excludes, and @Tag in action

This example runs with **JDK 17+**, Maven 3.9.x, and a Maven repository able to download plugins and JUnit Jupiter. It uses test classes without a database or HTTP server so results stay deterministic, while carrying clear labels simulating test groups. The integration class tests calculation logic combined with file writing via Java NIO (no database needed).

**Objectives:**

- Surefire selects `**/*Test.java` while excluding `**/*ExperimentalTest.java`.
- JUnit Jupiter test classes are labeled with `fast`, `smoke`, `slow`, `edge`, and `experimental` tags.
- Failsafe runs `*IT.java` during `integration-test`/`verify`.
- Observe test counts with `-Dgroups=fast`, `-DexcludedGroups=slow`, and `-Dtest`.
- A Java `main` program prints exactly `Test filters OK: 7`.

### 9.1. Directory structure

```text
test-filter-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/tests/
    │   ├── Calculator.java
    │   └── ReportWriter.java
    └── test/java/vn/example/tests/
        ├── CalculatorFastTest.java
        ├── CalculatorSlowTest.java
        ├── CalculatorEdgeTest.java
        ├── CalculatorExperimentalTest.java
        └── CalculatorIT.java
```

### 9.2. Complete POM

File `test-filter-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>test-filter-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <includes>
                        <include>**/*Test.java</include>
                    </includes>
                    <excludes>
                        <exclude>**/*ExperimentalTest.java</exclude>
                        <exclude>**/*IT.java</exclude>
                    </excludes>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>
                <executions>
                    <execution>
                        <id>integration-tests</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
                <configuration>
                    <includes>
                        <include>**/*IT.java</include>
                    </includes>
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

Reading the POM:

- Surefire selects 4 `*Test.java` class names, excludes one `*ExperimentalTest` class, leaving **3 unit test classes** eligible to run.
- `CalculatorIT.java` **is not** selected by Surefire due to the `*IT` suffix; Failsafe picks it up during `integration-test`.
- No default `groups` is configured in the POM, so `mvn test` runs test methods in the selected classes **regardless of tag**, except framework-disabled/conditional filters.
- Failsafe binds two goals to their default phases via goal descriptors; `mvn verify` runs the full phases and evaluates results.
- All Maven plugin versions are pinned for reproducible practice.

### 9.3. Standalone runnable Java class

File `src/main/java/vn/example/tests/Calculator.java`:

```java
package vn.example.tests;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }

    public static boolean isEven(int n) {
        return n % 2 == 0;
    }

    public static String format(int n) {
        return "n=" + n;
    }

    public static void main(String[] args) {
        System.out.println("Test filters OK: " + add(3, 4));
    }
}
```

File `src/main/java/vn/example/tests/ReportWriter.java`:

```java
package vn.example.tests;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReportWriter {
    private ReportWriter() {
    }

    public static void write(Path file, int a, int b) throws IOException {
        String content = "result=" + Calculator.add(a, b);
        Files.writeString(file, content, StandardCharsets.UTF_8);
    }
}
```

`ReportWriter` combines `Calculator` logic with Java NIO to illustrate an integration test performing file I/O. No real HTTP service or database is needed; the `integration` tag merely classifies the exercise here.

### 9.4. Fast + smoke: two test methods

File `src/test/java/vn/example/tests/CalculatorFastTest.java`:

```java
package vn.example.tests;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Tag("fast")
@Tag("smoke")
class CalculatorFastTest {
    @Test
    void addsNumbers() {
        assertEquals(7, Calculator.add(3, 4));
    }

    @Test
    void checksEvenNumber() {
        assertTrue(Calculator.isEven(8));
    }
}
```

These are **two methods**; the class-level tags apply to both. Running `-Dgroups=fast` or `-Dgroups=smoke` selects both methods.

### 9.5. Slow: one method

File `src/test/java/vn/example/tests/CalculatorSlowTest.java`:

```java
package vn.example.tests;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Tag("slow")
class CalculatorSlowTest {
    @Test
    void formatsDescription() {
        assertEquals("n=9", Calculator.format(9));
    }
}
```

The `slow` tag here is a **classification label to illustrate filtering**, not a claim that string concatenation is actually slow. In real projects, tag `slow` only on tests with genuinely expensive workloads or I/O.

### 9.6. Edge: one method

File `src/test/java/vn/example/tests/CalculatorEdgeTest.java`:

```java
package vn.example.tests;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Tag("edge")
class CalculatorEdgeTest {
    @Test
    void sumsOppositeValues() {
        assertEquals(0, Calculator.add(-4, 4));
    }
}
```

### 9.7. Experimental: has a test but excluded from the default unit suite

File `src/test/java/vn/example/tests/CalculatorExperimentalTest.java`:

```java
package vn.example.tests;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Tag("experimental")
class CalculatorExperimentalTest {
    @Test
    void checksFormattingExperiment() {
        assertEquals("n=0", Calculator.format(0));
    }
}
```

It compiles into a valid class and has one JUnit test method. However, `<exclude>**/*ExperimentalTest.java</exclude>` **drops the entire class from the default Surefire run**. This illustrates the difference between "a test exists in source" and "a test is executed."

**In real projects**, do not leave an experimental group excluded indefinitely: set review criteria, re-enabling conditions, and a separate CI job when appropriate.

### 9.8. Integration: one method run by Failsafe

File `src/test/java/vn/example/tests/CalculatorIT.java`:

```java
package vn.example.tests;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Tag("integration")
class CalculatorIT {
    @TempDir
    Path tempDir;

    @Test
    void writesReportFile() throws Exception {
        Path file = tempDir.resolve("report.txt");
        ReportWriter.write(file, 4, 5);
        assertEquals(
            "result=9",
            Files.readString(file, StandardCharsets.UTF_8)
        );
    }
}
```

`@TempDir` is provided by JUnit Jupiter, keeping the test independent of host-specific paths. The `*IT.java` name fits Failsafe usage. The test verifies calculation logic combined with file I/O rather than database access.

### 9.9. Commands and expected test counts

From `test-filter-demo`, with Maven 3.9.x and JDK 17+:

```bash
java -version
mvn --version

# Default unit-test suite: Fast 2 + Slow 1 + Edge 1 = 4 tests
mvn -B clean test

# Only classes with @Tag("fast"): 2 tests
mvn -B -Dgroups=fast test

# Exclude tests tagged "slow": Fast 2 + Edge 1 = 3 tests
mvn -B -DexcludedGroups=slow test

# Only one class: CalculatorSlowTest has 1 test method
mvn -B -Dtest=CalculatorSlowTest test

# Only one method: 1 test
mvn -B -Dtest="CalculatorFastTest#addsNumbers" test

# 4 Unit tests and 1 Failsafe Integration test
mvn -B clean verify

# Run the Java application without JUnit at runtime
java -cp target/test-filter-demo-1.0.0.jar vn.example.tests.Calculator
```

**Exact stdout of the final Java command:**

```text
Test filters OK: 7
```

**The test counts above are expected results for the files/POM in this lesson** when no parent/profile/CLI overrides exist and matching versions/providers are used. They are not the full Maven log. Maven also prints lifecycle logs, dependency downloads, test summaries, and environment-dependent warnings.

With `mvn -B clean verify`: Surefire in the `test` phase runs **4 unit test methods**, and Failsafe in `integration-test` runs **1 integration test method**; reports are stored separately. The Experimental class does not run in the default unit suite due to Surefire `excludes`. `-Dgroups=fast test` runs only the 2 Fast test methods; `-DexcludedGroups=slow test` still runs Fast and Edge.

**Do not test by copying all Java sources into a single file.** Each package/class path above must be created as its own file in the proper location. The project needs Maven to download JUnit Jupiter and build plugins on the first build.

### 9.10. Reports proving which tests ran

After `mvn test`:

```text
target/surefire-reports/
```

After `mvn verify`, you also get:

```text
target/failsafe-reports/
```

In these directories, XML/TXT reports verify which classes, how many methods, and pass/fail/skipped statuses occurred. For example, to confirm `CalculatorExperimentalTest` did not run in the unit suite, verify it **does not appear as an executed test in `surefire-reports`**, rather than looking only at `BUILD SUCCESS`.

You can re-run the unit suite with clear logging and archive CI outputs using standard artifact management. Do not overwrite Maven plugin report files manually.

### 9.11. Observing class selection vs. tag filtering separately

Expected table for the example:

| Command | Fast (2) | Slow (1) | Edge (1) | Experimental (1) | IT (1) |
| --- | --- | --- | --- | --- | --- |
| `mvn test` | Runs | Runs | Runs | Excluded by `excludes` | Failsafe not run |
| `mvn -Dgroups=fast test` | Runs | No | No | Excluded by `excludes` | Failsafe not run |
| `mvn -DexcludedGroups=slow test` | Runs | No | Runs | Excluded by `excludes` | Failsafe not run |
| `mvn -Dtest=CalculatorSlowTest test` | No | Runs | No | No | Failsafe not run |
| `mvn verify` | Runs | Runs | Runs | Excluded by `excludes` | Runs via Failsafe |

**Exception case:** `-Dtest=CalculatorExperimentalTest` can force-select a class excluded in the default run because `test` overrides normal includes/excludes. That is convenient for debugging, not advice to put experimental classes into the default pipeline.

## 10. How should includes/excludes and tags work together in large projects?

A clear convention usually outlasts complex patterns:

1. **Class names decide the lifecycle stage:** `*Test` for unit tests in Surefire, `*IT` for integration tests in Failsafe.
2. **Tags decide subdivisions inside that stage:** `fast`, `smoke`, `slow`, `db`, `edge`.
3. **Default CI runs all required checks:** do not drop 90% of tests just for a fast green job.
4. **Fast jobs are scoped explicitly:** use `groups=fast` on quick commit checks, while nightly/release runs the full suite.
5. **Apply multiple tags when appropriate:** e.g., `@Tag("fast")` and `@Tag("smoke")` do not require separate methods.
6. **Tags do not imply an execution engine:** JUnit 4, Jupiter, and TestNG still require compatible providers/engines.
7. **Monitor test counts:** if a POM change causes test counts to drop unexpectedly, treat it as a QA signal.
8. **Document exclude reasons:** avoid permanently excluding flaky tests and forgetting them.
9. **Avoid test order dependencies:** tests should be state-independent with explicit setup/teardown.
10. **Keep profiles/configs auditable:** minimize override layers, pin versions, and inspect effective POMs.

### 10.1. Example CI tiering

| Job | Sample command | Expected outcome |
| --- | --- | --- |
| Quick commit | `mvn -Dgroups=fast test` | Early feedback; does not replace full suite |
| Full PR unit | `mvn test` | Runs all unit tests selected by Surefire |
| Integration | `mvn verify` | Includes Failsafe `*IT` and unit tests |
| Nightly | `mvn verify` with full environment | Enables tests requiring DB/containers without hidden excludes |
| Debug | `mvn -Dtest=ClassName test` | Iterates on the exact test under investigation |

In environments with external resources, integration jobs may require containers, credentials, networking, or test data. Those requirements belong to **test fixtures and CI orchestration**, not automatic behavior of `includes` and `@Tag`.

### 10.2. When excludesFile/includesFile is needed

Surefire supports reading test pattern lists from external files via `includesFile`/`excludesFile` in supported versions. These help when lists become too long for the POM, but the files must remain in source control, document reasons, and match the line format documented for your exact plugin version.

Do not keep an unreviewed external excludes list outside the POM; it easily lets the test suite report "success" while critical tests no longer execute.

## 11. Common mistakes with tag expressions and XML

### 11.1. Forgetting to escape &

Invalid XML:

```xml
<groups>fast & !db</groups>
```

Valid XML:

```xml
<groups>fast &amp; !db</groups>
```

This error occurs **before JUnit discovery**, while Maven parses the POM. Do not try to fix it by changing the JUnit version.

### 11.2. Using -Dtags instead of -Dgroups

For Surefire + JUnit Platform, official documentation specifies **`groups`** to include tags and **`excludedGroups`** to exclude tags. Without another plugin/extension defining a custom property, `-Dtags=fast` is not a default substitute for `-Dgroups=fast`. A CLI property unreferenced by the plugin can simply be ignored.

### 11.3. Changing includes drops default patterns

When you add `<includes><include>**/*Test.java</include></includes>`, classes like `TestOrder.java` or `OrderTests.java` may stop matching. Audit file names or include all patterns actually needed. Do not assume Surefire appends all default patterns behind your custom list.

### 11.4. Adding @Tag while forgetting to include the class

A class named `OrderSpec.java` with `@Tag("fast")` is not selected automatically by Surefire's four default patterns. Rename the class, add a matching include, or use explicit selection. Tag filtering only applies **after the class is discovered**.

### 11.5. Tagging @Tag("integration") while keeping *Test name

If a class is named `DatabaseIntegrationTest.java`, it can match Surefire's defaults via the `*Test` suffix even if tagged `integration`. To avoid running DB tests in the unit phase, name them `*IT` for Failsafe or configure explicit excludes/filters. **A tag by itself is not a command to "run in the integration-test phase."**

### 11.6. Multiple frameworks without matching providers/engines

JUnit Jupiter tests need an appropriate engine (typically via `junit-jupiter`), JUnit 4 running under JUnit Platform needs Vintage Engine, and TestNG needs an engine/provider matching the Surefire version. Do not blame `includes` if a class is scanned yet no engine picks up its test methods.

### 11.7. Skipping vs. filtering

- `-DskipTests`: skips test execution per plugin handling; test sources still normally compile.
- `-Dmaven.test.skip=true`: skips both test compilation in supporting plugins and test execution.
- `-Dgroups=fast`: **runs selected tests**, does not mean "skip all tests."
- `-Dtest=SpecificTest`: selects an explicit subset, does not delete remaining test sources.

Do not use full skips in pipelines where the project requires quality verification.

## 12. Troubleshooting: when test count is 0 or results differ from expectations

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Tests run: 0` despite many test files | Names fail `includes` or `excludes` is too broad | Compare class names against patterns; check reports |
| Added `fast` tag yet test does not run | Class is excluded or provider does not recognize test | Check class filter, then JUnit engine/tag filter |
| `mvn -Dgroups=fast test` skips `OrderTest` | Class lacks `fast` tag | Inspect annotations at class/method level |
| `mvn test` still runs DB integration | `*Test` matches default; tag does not exclude it | Use `*IT`, Failsafe, or explicit excludes |
| `-Dtest=Name` reports no tests matching | Typo, wrong class/package, module lacks test | Check `target/test-classes`, module, `failIfNoSpecifiedTests` |
| Experimental class does not run yet test class/JAR exists | Excluded in Surefire | Expected; use intentional selection to run standalone |
| Failsafe `*IT` does not run on `mvn test` | Failsafe binds at `integration-test`/`verify` | Run `mvn verify` |
| XML parse error on `fast & !slow` | Unescaped `&amp;` | Fix POM XML syntax |
| `groups=smoke` behaves differently in JUnit 4 vs. TestNG | JUnit 4 category FQCN vs. TestNG group string | Follow framework-specific docs |
| `-Pfast-tests` enabled yet tag not selected | Profile missing Surefire `groups` or overridden | Inspect effective POM and active profiles |
| JUnit 4 tests not running alongside Jupiter | Missing Vintage Engine/provider for plugin version | Add matching engine/dependency |
| Right class selected yet wrong methods run | Tags, `@Disabled`, conditional, parameterized tests | Check test engine behavior and XML reports |
| `*IT` unexpectedly executed by Surefire | Overly broad `**/*` include or `-Dtest` | Audit actual includes and CLI args |
| Maven `BUILD SUCCESS` with zero tests run | Skip flags, wrong includes, `failIfNoTests=false` | Add a non-zero test count quality gate in CI |

### 12.1. Ordered diagnostic workflow

**Step 1 — identify module, plugin version, and command:**

```bash
mvn --version
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Check `maven-surefire-plugin`, `maven-failsafe-plugin`, versions, and `includes/excludes/groups/excludedGroups` after parent/profile merging. `help:effective-pom` requires the Help Plugin to be downloadable.

**Step 2 — inspect source and compiled class names:**

```text
src/test/java/.../OrderFastTest.java
src/test/java/.../OrderIT.java
target/test-classes/.../OrderFastTest.class
target/test-classes/.../OrderIT.class
```

Verify which files compiled successfully. Do not rely only on class names in the IDE if the build uses a custom `testSourceDirectory` or generated tests.

**Step 3 — run a specific test:**

```bash
mvn -Dtest=CalculatorFastTest test
```

If this runs yet default `mvn test` does not, investigate `includes`/`excludes`. If both fail, inspect compilation, dependencies, provider/engine, and test annotations.

**Step 4 — run a specific tag and inspect reports:**

```bash
mvn -Dgroups=fast test
```

Read `target/surefire-reports` to verify executed, skipped, failed, and errored counts. Do not infer from `BUILD SUCCESS` alone that critical tests ran.

**Step 5 — check Failsafe and phases:**

```bash
mvn verify
```

Inspect `target/failsafe-reports` and `*IT.java` files. If tests need external services, verify CI startup/teardown and run all the way through `verify`.

**Step 6 — debug if necessary:**

```bash
mvn -X -B test
```

Debug logs show Surefire configuration, includes/excludes, and providers, but can also expose local paths, infrastructure URLs, or sensitive data. Redact secrets before sharing.

## 13. Best practices for reliable test suites

1. Use clear `*Test` and `*IT` naming conventions, minimizing unnecessary include patterns.
2. Keep the two selection layers separate: **class globs** and **framework tags/groups**.
3. Apply meaningful tags based on test cost and dependencies, not guesswork.
4. Ensure a scheduled CI job **runs the full suite**, not only `fast`/`smoke`.
5. Review all excludes and set dates/criteria to re-enable temporarily excluded failing tests.
6. Do not use `@Disabled` to dodge hard tests; if justified, attach an issue/explanation in code review.
7. Pin versions of Surefire, Failsafe, JUnit/TestNG, and Java release.
8. Verify JUnit engines/providers in multi-framework projects when upgrading Surefire 3.5.x → 3.6.x.
9. Have CI alert on unexpected drops in test counts or zero-test runs.
10. With Failsafe, run full `verify` to report failures accurately and ensure cleanup.
11. Do not pass `-Dgroups` across an entire reactor without checking how it affects Surefire/Failsafe and each module.
12. In multi-module builds, `-Dtest` may fail to match in some modules; use `-pl` or controlled `failIfNoSpecifiedTests` when debugging.
13. Avoid hidden local environment dependencies; unit tests should run without DBs or CI secrets.
14. Compare XML reports before and after POM edits, rather than checking compile success alone.

## 14. Practice questions and answers

**Question 1.** An `OrderSpec.java` class has `@Tag("fast")`. With default Surefire settings, will `mvn -Dgroups=fast test` definitely run this test?

**Answer:** No. `OrderSpec` does not match the four default naming patterns. You must rename it or add an include first; tags only filter after the class is discovered.

**Question 2.** Surefire has `<includes>**/*Test.java</includes>` and `<excludes>**/*ExperimentalTest.java</excludes>`. `OrderExperimentalTest` has `@Tag("fast")`. In a default run with `groups=fast`, will it run?

**Answer:** No. The class is dropped by `excludes` before the JUnit tag layer. An explicit `-Dtest` selection can override normal class rules, but do not rely on tags to bypass `excludes`.

**Question 3.** Are JUnit Jupiter `@Tag("db")` and TestNG `@Test(groups="db")` the same annotation?

**Answer:** No. They belong to different frameworks, even though Surefire can use the `groups` parameter to filter labels in both when supported by the provider.

**Question 4.** Why does `<groups>fast & !slow</groups>` break the POM while `<groups>fast &amp; !slow</groups>` is valid?

**Answer:** Ampersand `&` must be escaped in XML text as `&amp;`. After XML parsing, the provider receives the tag expression `fast & !slow`.

**Question 5.** `mvn test` runs unit tests yet does not run `BillingIT.java`. Is Maven missing the integration test?

**Answer:** Not necessarily. `mvn test` stops before Failsafe's `integration-test`/`verify` phases. Run `mvn verify` if Failsafe is properly bound.

**Question 6.** How many methods should `mvn -Dtest=CalculatorFastTest#addsNumbers test` run in the example?

**Answer:** One method `addsNumbers` in `CalculatorFastTest`, assuming the provider/version supports method selection and no other filter blocks it.

**Question 7.** In JUnit 4, can `@Category(SlowTests.class)` be filtered with `<groups>slow</groups>` like Jupiter?

**Answer:** Not under the category type mechanism. You must specify the marker class name, e.g., `<groups>vn.example.legacy.SlowTests</groups>`.

**Question 8.** Why isn't a CI job running only `-Dgroups=fast` considered full testing?

**Answer:** It only runs tests tagged `fast` after class filtering; `slow`, `edge`, `integration`, or untagged tests may never execute. A full-suite job with reports and clear policy is required.

## Official documentation

- [Apache Maven Surefire — Inclusions and Exclusions of Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Surefire — Running a Single Test](https://maven.apache.org/surefire/maven-surefire-plugin/examples/single-test.html)
- [Apache Maven Surefire — Using JUnit 5 Platform / Filtering by Tags](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Apache Maven Surefire — Using JUnit 4 / Categories](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit.html)
- [Apache Maven Surefire — Using TestNG / Groups](https://maven.apache.org/surefire/maven-surefire-plugin/examples/testng.html)
- [Apache Maven Surefire — surefire:test Goal Parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven Failsafe — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Failsafe — Goals Overview](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [JUnit 5 — Tagging and Filtering](https://docs.junit.org/5.11.0/user-guide/#writing-tests-tagging-and-filtering)
