# Test Class Naming Discovery Rules and the Risk of Running Zero Tests in Maven

## 1. Why doesn't "BUILD SUCCESS" guarantee tests actually ran?

Maven can **compile test code successfully** and **finish the `test` phase without executing a single test method**. That is a notable risk when a team uses Maven Surefire Plugin to run unit tests: by default, Surefire only scans **test classes whose names match its conventions**. A class containing `@Test` methods whose name does not match can be **skipped** without any Java compilation error.

Example:

~~~java
package org.example.math;

import org.junit.jupiter.api.Test;

class CalculatorSpec {
    @Test
    void shouldAdd() {
        // A valid test method with JUnit Jupiter.
    }
}
~~~

The snippet above **is only an example fragment**, not a complete class or full test. Even with `@Test`, the class name `CalculatorSpec` **does not** belong to the four class name patterns that Surefire looks for by default. Without other configuration, it **is not automatically selected by Surefire** during the default class name scan.

Meanwhile, the same test placed inside `CalculatorTest` is typically selected because the class name ends with `Test`.

**Distinguish three outcomes:**

- **Test source compiled:** the Java compiler compiles files in `src/test/java` into `target/test-classes`. This does not prove tests ran.
- **Test class selected:** Surefire picks the class by pattern or `-Dtest` option, then hands it to the provider/test engine.
- **Test methods executed:** JUnit/TestNG actually finds and runs valid test cases; there might be none, or all might be disabled/filtered.

Therefore, **Maven build success ≠ tests actually executed ≠ adequate test coverage**.

This lesson explains Surefire's naming rules, why tests get skipped, how to fix naming or `includes/excludes`, differences from Failsafe, and how to prevent "0 tests" in CI.

## 2. Where does Surefire participate in the Maven lifecycle?

For a Maven project using `jar` packaging and standard lifecycle bindings:

~~~text
src/main/java                         src/test/java
      |                                     |
      v                                     v
compile phase                        test-compile phase
      |                                     |
      v                                     v
target/classes                       target/test-classes
                                            |
                                            v
                                    test phase / Surefire
                                            |
                                scan class names + excludes
                                            |
                                            v
                                   test provider / engine
                                            |
                                            v
                                   execute test cases
                                            |
                                            v
                               target/surefire-reports/
~~~

In the command:

~~~bash
mvn -B -ntp clean test
~~~

Maven runs the required phases to compile main code, compile tests, and then use Surefire to execute tests. `clean` deletes old output to reduce the risk of leftover test classes from a previous build.

In a simple project, the default paths are:

~~~text
src/test/java/                  # test source
target/test-classes/            # .class files after test-compile
target/surefire-reports/        # reports for tests that Surefire ran
~~~

**Do not misunderstand:** Surefire does not simply open every `.java` file containing the text `@Test`. It scans classes according to configured patterns and lets the provider/engine (e.g., JUnit Platform) determine which methods/test descriptors can actually execute.

If `mvn test` succeeds yet no test results appear, the first question should be **whether Surefire selected the right test classes**, before modifying test logic.

## 3. Maven Surefire's four default class name patterns

According to official Maven Surefire Plugin documentation, when **no custom `includes` are configured and `-Dtest` is not used to select specific tests**, Surefire looks for class names matching these patterns:

| Default pattern | Name style selected | Matching examples |
| --- | --- | --- |
| `**/Test*.java` | Names starting with `Test` | `TestCalculator.java`, `TestOrderService.java` |
| `**/*Test.java` | Names ending with `Test` | `CalculatorTest.java`, `OrderServiceTest.java` |
| `**/*Tests.java` | Names ending with `Tests` | `CalculatorTests.java`, `ValidationTests.java` |
| `**/*TestCase.java` | Names ending with `TestCase` | `CalculatorTestCase.java`, `PaymentTestCase.java` |

The `**/` syntax means in any package/subdirectory within the test output tree, not only the package root. `*` is a pattern wildcard, not a direct Java regex.

**Examples that do not match by default:**

| Class/source name | Selected by Surefire via the four patterns? | Why? |
| --- | --- | --- |
| `CalculatorSpec.java` | No | Does not have prefix `Test` or suffix `Test`, `Tests`, `TestCase`. |
| `CalculatorCheck.java` | No | "Check" suffix is not part of the convention. |
| `CalculatorShould.java` | No | Behavior-descriptive name does not equal a Surefire pattern. |
| `CalculatorIT.java` | No, under Surefire defaults | `IT` suffix is normally reserved for Maven Failsafe integration tests. |
| `SpecCalculator.java` | No | `Spec` prefix is not `Test`. |
| `Calculatortest.java` | No | Case differs from `*Test`; naming must match the exact pattern casing. |
| `TestCalculator.java` | Yes | Starts with `Test`. |
| `CalculatorTest.java` | Yes | Ends with `Test`. |
| `CalculatorTests.java` | Yes | Ends with `Tests`. |
| `CalculatorTestCase.java` | Yes | Ends with `TestCase`. |

These `*.java` patterns are **Surefire's conventional syntax for selecting test classes**; at execution time, Surefire operates on **compiled `.class` files** in `target/test-classes`. It does not recompile `.java` files per pattern; test compilation is a separate phase. For custom regex patterns, Surefire evaluates `.class` paths (see later sections).

You can read the official documentation directly: [Surefire — Inclusions and Exclusions of Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html).

## 4. Naming according to pattern still does not guarantee test methods exist

Suppose `src/test/java/org/example/math/CalculatorTest.java` contains:

~~~java
package org.example.math;

public class CalculatorTest {
    public void ordinaryMethod() {
        System.out.println("This is not a JUnit Jupiter test.");
    }
}
~~~

The name `CalculatorTest` **matches** `**/*Test.java`; the compiler can produce `CalculatorTest.class`. However, the method above **does not have `@org.junit.jupiter.api.Test`**, nor does it register a valid test descriptor for another provider/engine.

Therefore:

- **Surefire can select the class** by name.
- **JUnit Jupiter may find zero test methods** inside the class.
- This class **is not counted as an executed unit test** merely because its name contains `Test`.

Conversely, a class with a valid `@Test` named `CalculatorSpec` can still be **excluded by Surefire before JUnit discovery** if not selected via patterns or CLI options.

**Two separate conditions must both hold** (for the JUnit Jupiter example project):

1. The class resides in **the proper test output** and is selected by Surefire by name or via a Surefire-supported selector.
2. A suitable **test engine/provider** is present along with valid test methods/descriptors that are not completely filtered out or disabled.

Naming conventions alone cannot replace a test engine, and annotations alone cannot replace Surefire class selection.

## 5. JUnit Jupiter, JUnit Platform, and annotations

With JUnit 5, Surefire coordinates with **JUnit Platform** and a **TestEngine** to run tests (usually the Jupiter engine). Commonly required elements:

- JUnit Jupiter dependency in project `scope=test` so the compiler sees `@Test`, `Assertions`, and the required engine.
- A Maven Surefire Plugin version supporting JUnit Platform (e.g., `3.5.2` in the complete POM in Section 7).
- Test class matching scan rules or explicitly selected.
- Test methods recognized by Jupiter, such as `@Test`, `@ParameterizedTest`, `@RepeatedTest`, `@TestFactory` from the corresponding API.
- Not eliminated by tag filters, engine filters, custom includes/excludes, or disabled configuration.

Example Maven dependency:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
~~~

This is a **`project/dependencies` fragment**, not a standalone POM. The `junit-jupiter` artifact bundles JUnit Jupiter API/engine for the example. **Do not** place the JUnit test API only inside Surefire's `plugin/dependencies` and expect `src/test/java` to import it.

**Another warning:** a properly named class where every test is `@Disabled`, filtered out by tags (`groups`/`excludedGroups`), or excluded by environment conditions produces no useful execution. Logs/reports may show `skipped` metrics, while coverage still does not increase. `failIfNoTests` does not replace checking test counts and test effectiveness.

## 6. What causes a test to be skipped without an error?

Situations you should actively check:

1. **Class name mismatch:** `CalculatorSpec` has `@Test` but does not match default `Test*`/`*Test`/`*Tests`/`*TestCase`.
2. **Wrong directory:** file is in `src/main/java` instead of `src/test/java`; Maven does not treat it as test source under the default layout.
3. **Tests not compiled:** `-Dmaven.test.skip=true` was used or test compiler/source root is missing.
4. **Wrong test engine:** JUnit API compiles, but the JUnit Jupiter engine is not properly supplied.
5. **Custom includes too narrow:** POM only includes `**/*FastTest.java`, dropping `CalculatorTest`.
6. **Custom excludes too broad:** `**/*Test.java` in `excludes` drops all classes ending in `Test`.
7. **Running only another test:** `-Dtest=SomeOtherTest` overrides the selected class set; remaining tests do not run.
8. **Tag/group filtering:** e.g., running only `fast` when all existing tests are tagged `slow`.
9. **`@Disabled`/conditional execution:** engine discovers the test but marks it skipped.
10. **Nested classes:** Surefire excludes `**/*$*` by default when scanning class files; see Section 12 on JUnit `@Nested` to avoid false conclusions.
11. **Confusing Surefire with Failsafe:** `OrderIT` follows the integration-test convention, not default Surefire unit tests.
12. **In the wrong module:** Maven command run from reactor root with `-pl` selects a module other than the one containing the tests.
13. **Lifecycle/test goal did not run:** `skipTests`, profiles, plugin executions, different packaging, or CI calling `compile` instead of `test`.
14. **Test exists in source but output is stale:** forgot to run `clean` after renaming and old `.class` files remain in compiler output.
15. **Provider/JDK/module path incompatibility:** under Java 9+ JPMS, test runtime may face module visibility/engine issues; this is distinct from pure naming.

Many of these causes do not trigger compiler errors because **the test file is valid Java source**. That is why CI must verify **the number of tests actually executed**, rather than only looking at Maven's exit status.

## 7. Complete Maven and Java 17 example: 2 tests selected, 1 test skipped by name

Create a single-module Maven project with two JUnit Jupiter test classes:

- `CalculatorTest`: has **2 test methods**; selected by Surefire by default.
- `CalculatorSpec`: has **1 test method**; valid for JUnit Jupiter, yet its name **does not match default Surefire rules**.

Because of this design, a single `mvn clean test` distinguishes **compiled tests** from **executed tests**.

Structure:

~~~text
surefire-naming-demo/
├── pom.xml
└── src/
    ├── main/java/org/example/math/Calculator.java
    └── test/java/org/example/math/
        ├── CalculatorTest.java
        └── CalculatorSpec.java
~~~

Environment: JDK 17+, Maven 3.9.x or compatible, and a repository capable of supplying Maven plugins/JUnit artifacts if not cached yet. The project requires no external server or database.

### 7.1. Complete pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>surefire-naming-demo</artifactId>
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
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <!-- Guard against a successful build with no tests. -->
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Important note about the guard:** In the sample POM, `<failIfNoTests>true</failIfNoTests>` is enabled. This is an **intentional choice** for modules required to have unit tests, **not Surefire's default**. By default, `failIfNoTests` is `false` (see Section 10). Enabling the guard makes the "no tests selected" experiment fail intentionally instead of silently reporting BUILD SUCCESS.

`junit-jupiter` is in **project test scope**; `maven-surefire-plugin` is in `build/plugins`. These are two distinct roles.

### 7.2. src/main/java/org/example/math/Calculator.java

~~~java
package org.example.math;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int a, int b) {
        return a + b;
    }
}
~~~

This is a standalone Java class using no libraries outside the JDK. The package name, class name, and file path follow Java conventions.

### 7.3. src/test/java/org/example/math/CalculatorTest.java

~~~java
package org.example.math;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsPositiveNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void supportsNegativeNumbers() {
        assertEquals(-2, Calculator.add(-5, 3));
    }
}
~~~

`CalculatorTest` is a **package-private class**, valid in JUnit Jupiter; JUnit 5 does not require every test class or method to be `public`. It has exactly **2 methods annotated with `@Test`**. The class name ends with `Test`, matching Surefire's `**/*Test.java`.

### 7.4. src/test/java/org/example/math/CalculatorSpec.java

~~~java
package org.example.math;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CalculatorSpec {
    @Test
    void additionIsReversibleWithOppositeNumber() {
        assertEquals(0, Calculator.add(9, -9));
    }
}
~~~

The code here is also a **valid JUnit Jupiter test** and is compiled by the test compiler. However, `CalculatorSpec` **does not** match Surefire's default naming patterns. During a normal run, that class **is not automatically selected**; this is the naming error the lesson demonstrates.

### 7.5. Running the project and reading results

From the directory containing `pom.xml`:

~~~bash
mvn -B -ntp clean test
~~~

By design of the three Java files and the POM configuration above, assuming no other tests or filters:

- `Calculator.java` compiles into `target/classes`.
- **Both** `CalculatorTest` and `CalculatorSpec` are compiled by the test compiler into `target/test-classes`.
- Surefire selects `CalculatorTest` by default.
- JUnit Jupiter executes **2 test methods** of `CalculatorTest`.
- The method in `CalculatorSpec` **does not run** without a custom include or `-Dtest`.

An **illustrative result summary snippet** in the Surefire log:

~~~text
Running org.example.math.CalculatorTest
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
~~~

This is a condensed example of the **statistical content**, not a claim that the Maven log has literally two unprefixed lines; Surefire may insert `[INFO]`, timestamps, and other report lines. The **expected test count from the sample sources = 2** when nothing else changes.

Typical report paths:

~~~text
target/
├── classes/org/example/math/Calculator.class
├── test-classes/org/example/math/CalculatorTest.class
├── test-classes/org/example/math/CalculatorSpec.class
└── surefire-reports/
    ├── TEST-org.example.math.CalculatorTest.xml
    └── org.example.math.CalculatorTest.txt
~~~

The tree is abbreviated; Maven metadata or other report files may exist. Key distinction to observe: having `CalculatorSpec.class` in `test-classes` **does not mean** it has a report or executed test cases. XML reports for executed test classes/engines provide better evidence.

## 8. Explicitly running a non-matching class with -Dtest

Surefire allows selecting a test class via the `test` user property without immediately editing default POM rules:

~~~bash
mvn -B -ntp -Dtest=CalculatorSpec test
~~~

In the example, because `CalculatorSpec` was already compiled and has a valid `@Test`, this targeted selection runs **1 test method**:

~~~text
Running org.example.math.CalculatorSpec
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
~~~

This is still an **abbreviated report snippet**, not guaranteed verbatim Maven stdout. `-Dtest=CalculatorSpec` proves that the **JUnit test itself is not broken**, simply **not scanned automatically by Surefire's default patterns**.

Select a single method using syntax supported by Surefire/JUnit Platform:

~~~bash
mvn -B -ntp "-Dtest=CalculatorTest#addsPositiveNumbers" test
~~~

With that single method, only **1 test method** is selected in the sample scenario. `#` may need quoting in some shells; quoting reduces the risk of special-character handling by the shell.

**Caution:** Running `-Dtest` in a local IDE/terminal **does not fix CI running `mvn test` without `-Dtest`**. It is a diagnostic or targeted execution tool; long-term, follow proper naming conventions or configure shared includes.

## 9. Permanent fixes: rename the class or configure includes

There are two common ways for Surefire to automatically run `CalculatorSpec` during `mvn test`.

### 9.1. Preferred approach: rename the class per convention

Rename:

~~~text
src/test/java/org/example/math/CalculatorSpec.java
~~~

to:

~~~text
src/test/java/org/example/math/CalculatorSpecTest.java
~~~

and update the declaration:

~~~java
class CalculatorSpecTest {
    @Test
    void additionIsReversibleWithOppositeNumber() {
        org.junit.jupiter.api.Assertions.assertEquals(0, Calculator.add(9, -9));
    }
}
~~~

This Java snippet only replaces the **test class content after renaming**, not a new file added alongside `CalculatorSpec.java`. Delete/rename the old file properly; avoid leaving **two classes executing the same test** if your goal is simply renaming.

Then run:

~~~bash
mvn -B -ntp clean test
~~~

If the project contains only the sources in this lesson, expected results:

~~~text
CalculatorTest:      2 test methods
CalculatorSpecTest:  1 test method
TOTAL:               3 tests
~~~

This summarizes **test counts derived from the sample code**, not verbatim logs. The renamed class matches `**/*Test.java`. Use `clean` to remove the old `CalculatorSpec.class` and avoid confusion while experimenting.

**Advantages:** no special Surefire configuration needed, easy for code reviews, follows standard Java project conventions.

### 9.2. When an organization uses *Spec names: add includes

If `CalculatorSpec` is mandated by team testing style, configure Surefire:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <failIfNoTests>true</failIfNoTests>
        <includes>
            <include>**/Test*.java</include>
            <include>**/*Test.java</include>
            <include>**/*Tests.java</include>
            <include>**/*TestCase.java</include>
            <include>**/*Spec.java</include>
        </includes>
    </configuration>
</plugin>
~~~

This is a **plugin configuration fragment** meant to **replace/update the existing Surefire plugin section** in the POM. **Do not** add a second Surefire plugin block of the same type just to change `includes`.

Once `<includes>` is configured, your declared rules govern the class set Surefire selects. Therefore, the snippet above **keeps all four default patterns and adds `**/*Spec.java`**. If you only put `**/*Spec.java`, classes like `CalculatorTest` or `TestCalculator` may stop being selected.

With the original sample POM before renaming the class, replacing the plugin configuration with the snippet above lets `mvn clean test` select both `CalculatorTest` and `CalculatorSpec`, running **3 tests** in total.

**Warning:** Do not enable overly broad patterns like `**/*.java` or `**/*.*` just to "run everything." That can cause Surefire to scan helper, abstract, or utility classes, cluttering logs or triggering unwanted provider behavior. An explicit convention is easier to audit.

## 10. Important guards: failIfNoTests and failIfNoSpecifiedTests

One of the biggest sources of "false assurance" is the **default value of `failIfNoTests`**.

In Surefire:

| Parameter | Default per Surefire docs | Meaning |
| --- | --- | --- |
| `failIfNoTests` | `false` | When **no tests are available to run** in a Surefire execution, the build usually **does not fail solely due to 0 tests**. |
| `failIfNoSpecifiedTests` | `true` | When the user **specifies tests via `-Dtest=...`** and no matching tests run, the build **fails** by default. |

Source: [Maven Surefire Plugin — surefire:test parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html).

**Surprising default example:**

~~~text
Project has test source: CalculatorSpec.java
Surefire has no custom includes and no -Dtest
  --> No test class matched by default names
  --> 0 tests
  --> failIfNoTests defaults to false
  --> Maven can report BUILD SUCCESS
~~~

Conversely:

~~~bash
mvn -B -ntp -Dtest=MissingCalculatorTest test
~~~

If no matching class exists, Surefire defaults to `failIfNoSpecifiedTests=true`, so this usually produces an **intentional build failure**. It does not prove that normal `mvn test` runs without `-Dtest` will also fail on 0 tests.

### Enable the guard on modules required to have tests

In `maven-surefire-plugin`:

~~~xml
<configuration>
    <failIfNoTests>true</failIfNoTests>
</configuration>
~~~

When the project finds no tests to run in a Surefire execution, the build fails rather than silently passing. You can pass the supported user property:

~~~bash
mvn -B -ntp -DfailIfNoTests=true clean test
~~~

Note: if the POM defines an explicit `<configuration>`, CLI overrides depend on Maven parameter binding and configuration merging. For readable CI policy, **explicitly set `<failIfNoTests>true</failIfNoTests>` in the plugin config of modules needing the guard** and inspect the effective POM.

**Guard limitation:** It catches situations where **no tests run at all** according to Surefire semantics, but it does not guarantee every expected test file was selected or that the suite has adequate coverage. In our example, `CalculatorTest` already ran 2 methods, so `failIfNoTests=true` **does not detect that `CalculatorSpec` was missed**. CI may need minimum test count/report checks or source naming audits.

### Safe 0-tests experiment

In **a copy** of the example project from Section 7, rename **both the file and the class**:

~~~text
CalculatorTest.java --> CalculatorCheck.java
class CalculatorTest --> class CalculatorCheck
~~~

Keep `CalculatorSpec.java`. Then run:

~~~bash
mvn -B -ntp clean test
~~~

Now **neither** test class (`CalculatorCheck` and `CalculatorSpec`) matches the four default patterns. With `failIfNoTests=true` configured, Surefire should **mark the command failed because no tests were available to run**, provided no skip/profile overrides apply.

Do not rename only the **file name** while forgetting the class name: with a Java package-private class, the compiler may still emit `CalculatorTest.class` and Surefire will still match the old class name. Rename the class too, and run `clean` so no stale `.class` file remains. After the experiment, restore the original file/class to keep the example runnable.

## 11. Selecting tests via CLI -Dtest vs. default selection

The `-Dtest` option is useful for targeted test runs:

~~~bash
mvn -B -ntp -Dtest=CalculatorTest test
mvn -B -ntp -Dtest=CalculatorSpec test
mvn -B -ntp "-Dtest=CalculatorTest#addsPositiveNumbers" test
~~~

Meaning:

- `CalculatorTest`: runs the class with that name.
- `CalculatorSpec`: explicitly selects a class outside default naming.
- `CalculatorTest#addsPositiveNumbers`: selects a specific method (when supported by Surefire/JUnit Platform).

Wildcards or patterns can be used per plugin syntax:

~~~bash
mvn -B -ntp "-Dtest=*Test" test
~~~

**Difference:** `-Dtest` is a **test selection filter for the current run**; it can override default includes. When no class/method matches, `failIfNoSpecifiedTests` typically fails the build.

Do not hardcode `-Dtest=CalculatorTest` in an overall CI job because it **runs only the specified class** and can silently omit newly added test classes. If you need smoke tests, configure a separate job and keep a job that runs the full suite.

In a multi-module Maven reactor, `-Dtest=ClassName` can cause **a module lacking that class** to fail because `failIfNoSpecifiedTests` applies wherever Surefire executes. Consider `-pl` or targeted configuration of `failIfNoSpecifiedTests`; do not disable the flag globally without understanding the consequences.

## 12. Excludes and nested classes: important nuances

Surefire also has a default exclusion pattern for inner classes:

~~~text
**/*$*
~~~

The `$` symbol commonly appears in `.class` filenames of **nested/member classes**, for example:

~~~text
CalculatorTest.class
CalculatorTest$NestedCases.class
~~~

According to Surefire documentation, nested classes **are not scanned as standalone test classes** due to default excludes. This helps avoid scanning duplicate helper/inner classes.

**However, for JUnit Jupiter `@Nested`, make an important distinction:** a `@Nested` class can be **discovered by JUnit Platform as a test container inside an enclosing test class already selected by Surefire**. Excluding `*$*` in Surefire does not mean all Jupiter `@Nested` tests are automatically skipped; they can execute through their outer class.

Illustrative example:

~~~java
package org.example.math;

import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class OuterTest {
    @Nested
    class InnerCases {
        @Test
        void nestedTestIsDiscoveredThroughOuter() {
            assertEquals(2, 1 + 1);
        }
    }
}
~~~

This is a **separate test class** `OuterTest.java`, not an addition to the Calculator project in Section 7 if you want to keep the expected test count = 2. `OuterTest` matches `*Test` and JUnit Jupiter can discover `InnerCases` via the enclosing test class.

**Custom excludes can also hide valid tests:**

~~~xml
<configuration>
    <excludes>
        <exclude>**/*SlowTest.java</exclude>
        <exclude>**/experimental/**</exclude>
    </excludes>
</configuration>
~~~

This is a **Surefire configuration fragment**. With this setup, `CustomerSlowTest` is excluded even though its name matches default includes. If an organization maintains permanent excludes, review them periodically so "temporarily skipping a hard test" does not turn into permanent omission.

Do not remove the default nested exclusion just to fix an unexecuted `CalculatorSpec`; those are two unrelated issues.

## 13. Path-based and regex includes/excludes: avoid misreading patterns

Patterns such as:

~~~text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
**/*Spec.java
~~~

are **Ant-style patterns** that Surefire evaluates against compiled classes (even though the patterns use the `.java` suffix). They use `/` to represent package/subdirectory levels.

Surefire also supports regex with the syntax:

~~~text
%regex[.*Spec.*]
~~~

**Caution with regex:** Surefire regex matching operates on **`.class` paths**, uses forward slashes `/`, and requires careful attention to full-path matching rather than simple source filename patterns. An expression like `.*Spec.*` can inadvertently match many classes with `Spec` anywhere in the name or path, so when you only want the `Spec` suffix, **Ant-style `**/*Spec.java`** is clearer in training examples.

Full package/class name patterns can be declared in supported Surefire versions, but avoid mixing regex and Ant-glob mechanically. Read [Inclusions and Exclusions](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html) and verify the actual test count after any change.

Cases requiring extra care:

- **Case sensitivity:** `CalculatorTest` differs from `Calculatortest`.
- **Package path:** `org/example/math/` differs from dotted `org.example.math` in regex path matching.
- **Extension:** Surefire handles `.java` in Ant-style includes to match output classes; regex matches `.class`.
- **Inner class `$`:** excluded by default.
- **Compiled test class with custom name:** the class still exists in `target/test-classes` even when not selected.
- **Custom includes replace defaults:** to keep all four defaults, list them alongside your custom rule.

## 14. Surefire and Failsafe have different naming conventions

Maven Surefire Plugin typically serves **unit tests** in the `test` phase. Maven Failsafe Plugin typically serves **integration tests** with `integration-test` and `verify` goals when properly configured.

Per Maven Failsafe documentation, default patterns are typically:

| Plugin | Default patterns |
| --- | --- |
| **Surefire** | `**/Test*.java`, `**/*Test.java`, `**/*Tests.java`, `**/*TestCase.java` |
| **Failsafe** | `**/IT*.java`, `**/*IT.java`, `**/*ITCase.java` |

Common scenario:

~~~text
src/test/java/org/example/OrderServiceTest.java  --> Surefire
src/test/java/org/example/OrderServiceIT.java    --> Failsafe (if bound)
src/test/java/org/example/OrderServiceSpec.java  --> Not matched by default in either group
~~~

**Note:** Simply naming a file `OrderServiceIT` **does not make Failsafe run**. If the project has not configured the plugin/executions, `mvn verify` will not run integration tests via Failsafe. Similarly, Failsafe has its own include/exclude settings; editing Surefire includes does not adjust Failsafe.

A **separate illustrative POM snippet** to bind Failsafe into the lifecycle:

~~~xml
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
~~~

This is a **`build/plugins` fragment**, not required in the Calculator example POM. For real integration systems, you must also prepare the integration test environment and handle data/cleanup, not just change the suffix.

If `OrderServiceIT` is ignored by Surefire while Failsafe is not bound, **no plugin runs that test**. That is a very common configuration gap when teams convert unit tests into integration tests.

## 15. Reading Surefire Reports to see what actually ran

After running:

~~~bash
mvn -B -ntp clean test
~~~

inspect the directory:

~~~text
target/surefire-reports/
    TEST-org.example.math.CalculatorTest.xml
    org.example.math.CalculatorTest.txt
~~~

File names depend on the test class/engine and configuration. Additional report files or different formats may appear if the plugin is customized.

A typical XML file looks similar to:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="org.example.math.CalculatorTest"
           tests="2" errors="0" skipped="0" failures="0"
           time="0.001">
    <!-- Testcase details and properties omitted in this illustration -->
</testsuite>
~~~

This is an **illustrative XML fragment**, not a verbatim report from a real run (timing and metadata vary). When reviewing reports, check:

- **`tests`**: number of test cases reported.
- **`failures`** and **`errors`**: failing cases.
- **`skipped`**: cases not executed due to skips/disabled state.
- Which test classes **have reports**, and which classes have `.class` files **without reports**.
- Provider, forked JVM, and test engine errors if the suite failed to run.

Do not infer from "a new report file was created" that every expected test ran; only selected classes processed by the engine normally produce reports. With parallel runs or test retries, counts/report layouts may vary by version.

**Verifiable CI check:** after a full test run, the actual number of executed tests (`tests - skipped` per the applicable report semantics) should exceed a reasonable threshold, and key suites must have reports. `failIfNoTests=true` is the first line of defense, **not** proof of adequate test coverage.

## 16. Configuring CI so it never silently accepts 0 tests

A sound pipeline must clarify: **is this module required to have unit tests?**

If **yes**, set:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <failIfNoTests>true</failIfNoTests>
    </configuration>
</plugin>
~~~

and run:

~~~bash
mvn -B -ntp clean verify
~~~

`verify` in a standard JAR lifecycle goes through `test` and gives Surefire a chance to run. However, if `skipTests`, `maven.test.skip`, profile overrides, or special plugin executions exist, inspect logs/effective POM rather than trusting the goal name alone.

**A GitHub Actions example using Maven Wrapper if the repository already has `mvnw`:**

~~~yaml
name: Java unit tests
on:
  push:
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Test with Surefire
        run: ./mvnw -B -ntp clean verify
~~~

This is a **CI configuration fragment** for repositories that actually include Maven Wrapper; **the sample project in Section 7 does not provide `mvnw`**. For repositories without the Wrapper, CI should install a team-managed Maven version and invoke `mvn`. A build with no selected tests will fail because the sample POM enables `failIfNoTests`.

To increase reliability, CI can:

1. Publish `target/surefire-reports` as an artifact after the job.
2. Verify actual executed test counts per module, not only `mvn`'s exit status.
3. Enforce minimum test counts for modules required to have tests if supported by pipeline/tooling.
4. Run coverage checks (e.g., JaCoCo) aligned with goals; 2 passing tests do not mean adequate coverage.
5. Run Failsafe separately for integration tests rather than expecting Surefire to pick up `*IT` names.
6. Ensure no unintended skip flags are active.
7. Review naming conventions in pull requests.
8. Save full test reports for core modules, not only a single report from the root aggregator.

Do not stack excessive guard layers into learning examples and assume every project must match identically: a module containing only models/codegen/BOM **can validly have no unit tests**, and policies should match each module's purpose.

## 17. Multi-module reactor: where "0 tests" is even harder to spot

With a Maven reactor:

~~~text
root/pom.xml
├── domain/pom.xml
│   └── src/test/java/.../DomainTest.java
├── api/pom.xml
│   └── src/test/java/.../ApiSpec.java
└── cli/pom.xml
    └── src/test/java/.../CliTest.java
~~~

Suppose each child uses `jar` packaging and the parent uses `pom` packaging:

- `domain` has `DomainTest` → Surefire runs when bound.
- `api` has `ApiSpec` → may get **0 tests** under default naming.
- `cli` has `CliTest` → Surefire runs.
- The root parent with `pom` packaging has no test source by design; **do not treat the root having no tests as a bug when it does not execute Surefire**.

Looking only at the overall build, you might see some suites run and `BUILD SUCCESS` while **the `api` module ran nothing**. Check **per-module reports**:

~~~text
domain/target/surefire-reports/
api/target/surefire-reports/
cli/target/surefire-reports/
~~~

Set `failIfNoTests=true` for the `api` module if every PR requires unit tests; however, if another module has no tests by architecture, scope the guard to the modules that need it rather than forcing it indiscriminately and failing parent/utility modules.

Maven module selection commands:

~~~bash
mvn -pl :api -am test
mvn -pl :api test
~~~

They require a real reactor with artifactId `api` and may require upstream modules to be built/installed. `-pl` selects **Maven projects**, not test classes. `-Dtest=ApiSpec` selects **test classes** in Surefire; the two options serve two different selection layers.

When running `-Dtest=SomeClass` across the entire reactor, modules lacking that class may fail due to `failIfNoSpecifiedTests=true`, even when normal builds have no naming issue. Distinguish **default scan configuration**, **targeted single-test selection**, and **Maven module selection**.

## 18. Skip flags: are tests skipped due to naming or intentionally bypassed?

Common Maven test-related flags:

| Flag/config | Typical behavior | Risk when reading results |
| --- | --- | --- |
| `-DskipTests` or Surefire `skipTests=true` | Skips **running tests**, while test sources may still compile. | BUILD SUCCESS without testing; not a naming bug. |
| `-Dmaven.test.skip=true` | Skips both **test compilation and test execution** for plugins honoring the property. | No new output; do not infer from stale test classes. |
| `-Dtest=CalculatorTest` | Selects a single test class. | Other classes do not run due to an **explicit filter**, not naming errors. |
| `-DfailIfNoTests=true` | Requires Surefire to fail if no tests are available to run, when the plugin actually executes. | Does not guarantee all test sources were selected. |
| `-Dsurefire.failIfNoSpecifiedTests=false` | Allows zero matches for `-Dtest` filter. | Can mask typos in class names; avoid enabling casually. |

Properties and behaviors must be verified against the exact Surefire/Failsafe version; in projects with profiles/plugin inheritance, the effective configuration is what the plugin receives.

If logs show `Tests are skipped.`, do not blame `*Test` patterns for everything. Check CLI flags, POM properties, profiles, CI environment, and Maven Help Plugin `effective-pom`.

**For CI:** do not use `-DskipTests` in a job meant to verify tests. A fast-packaging job may intentionally skip tests, provided another job proves tests were executed.

## 19. Quick diagnostic table

| Symptom | Most likely cause | How to check |
| --- | --- | --- |
| Class `CalculatorSpec` has `@Test`, missing from Surefire reports. | Does not match default patterns. | Run `-Dtest=CalculatorSpec`; rename to `CalculatorSpecTest` or add an include. |
| `mvn test` BUILD SUCCESS but no test report appears. | `failIfNoTests` defaults to false, or plugin skipped/not executed. | Check Surefire logs, test source layout, naming, flags, and effective POM. |
| `-Dtest=MissingTest` fails while normal `mvn test` passes. | `failIfNoSpecifiedTests` defaults to true, `failIfNoTests` defaults to false. | Verify both parameters in Surefire docs. |
| Class `CalculatorTest` is selected yet `Tests run: 0`. | No valid test descriptor, engine mismatch/filter. | Check `@Test`, JUnit Jupiter engine, tags, `@Disabled`, provider. |
| Java compiler compiles `CalculatorSpec.java` yet Surefire does not run it. | Test compile and test execution are separate phases. | Compare `target/test-classes` with `surefire-reports`. |
| After renaming a test class, Surefire still runs the old class. | `target/test-classes` still has stale `.class`. | Run `mvn clean test`. |
| `OrderIT` does not run on `mvn test`. | Surefire naming excludes `*IT`. | Configure Failsafe or intentional custom Surefire include. |
| `mvn verify` does not run `OrderIT`. | Failsafe not bound or profile inactive. | Inspect `build/plugins/executions` and Failsafe reports. |
| JUnit 5 test compiles yet does not run. | Missing/wrong TestEngine or outdated plugin. | Use `junit-jupiter` + a supporting Surefire version; inspect logs. |
| A test has `@Disabled`, suite reports skipped. | JUnit engine intentionally skips it. | Check report `skipped` count, tag/annotation conditions. |
| Adding custom includes makes old tests vanish. | New rules replace the default list. | Keep the 4 defaults if adding `*Spec`. |
| Nested class runs via JUnit `@Nested` despite Surefire excluding `**/*$*`. | JUnit discovers nested containers via the outer class. | Check outer class name and JUnit report; do not conflate the two discovery layers. |
| Only the `api` module has zero tests in reactor. | Wrong test name in that module or module-specific config. | Inspect per-module reports and `-pl :api`. |
| Build runs tests yet coverage is very low. | Test selection is only a necessary condition. | Add coverage thresholds/review, not just `failIfNoTests`. |
| `-Dtest=CalculatorTest` at root fails other modules. | Explicit test filter has no matching class in every module. | Use `-pl` or adjust configuration as intended. |
| Test method named `testSomething` without `@Test` in JUnit Jupiter. | JUnit Jupiter does not infer test methods from prefixes alone. | Add the appropriate annotation; do not confuse with JUnit 3/4 conventions. |

**Diagnostic path:** start with **which phase ran** → **did test sources compile** → **do test classes match patterns** → **did the engine recognize test methods** → **are there filters/skips** → **do reports actually list test cases**. Read logs and reports **of the right module** to avoid drawing conclusions from another module's output.

## 20. Code review and CI checklist

- [ ] Unit test sources reside in `src/test/java` (or an explicitly configured test source root).
- [ ] Unit test class names match `Test*`, `*Test`, `*Tests`, or `*TestCase`; if the team uses `*Spec`, Surefire includes are explicitly configured.
- [ ] Test classes contain **valid test methods** for the right framework and engine, not just names ending in `Test`.
- [ ] JUnit Jupiter API/engine is declared in project `test` scope with a supporting Surefire version.
- [ ] Surefire plugin version is pinned in POM/parent rather than relying on uncontrolled Maven defaults.
- [ ] Custom includes **do not accidentally drop** the four default rules still used by the project.
- [ ] Custom excludes, tags, and disabled conditions are reviewed so critical tests are not hidden.
- [ ] `failIfNoTests=true` is enabled on modules required to have tests, with intentional exceptions for test-free modules.
- [ ] CI does not enable `skipTests`/`maven.test.skip` in verification jobs.
- [ ] `mvn clean test` or `clean verify` is run after renames to remove stale class files.
- [ ] Test reports confirm the actual number of executed tests; check `tests`, `skipped`, `errors`, `failures`.
- [ ] Do not hardcode `-Dtest` in a full-suite job assuming all tests run.
- [ ] Integration tests named `IT*`/`*IT`/`*ITCase` have an appropriate Failsafe execution if used.
- [ ] Each module in a reactor has appropriate reports/guards matching its role.
- [ ] Coverage checks or test suite inventory rules exist when the risk of missing a file is high.
- [ ] Build logs/checksums/reports are retained per CI policy so real results remain traceable.

## 21. Self-check questions

1. **A class named `PaymentSpec` has `@Test` and compiles successfully. Will Maven Surefire run it by default?**  
   Not based on `@Test` alone. `PaymentSpec` does not match the four default include patterns. It must be renamed, included via configuration, or explicitly selected.

2. **What are four valid class name examples under default rules?**  
   `TestPayment`, `PaymentTest`, `PaymentTests`, `PaymentTestCase`.

3. **Why can `PaymentTest` be scanned yet execute zero test methods?**  
   Because JUnit/TestEngine must also recognize valid test descriptors, annotations, provider, and filters.

4. **What is the default for `failIfNoTests`?**  
   `false`. If Surefire has no tests to run, the build can still succeed.

5. **What is the default for `failIfNoSpecifiedTests`?**  
   `true` when `-Dtest=...` is specified and no matching test executes.

6. **Does enabling `failIfNoTests=true` catch `CalculatorSpec` not running while `CalculatorTest` still runs 2 tests?**  
   No. It does not guarantee all expected test classes run; it only prevents zero-test builds under plugin semantics.

7. **Why should you run `mvn clean test` after renaming a test?**  
   To remove the compiled `.class` of the old class name from `target/test-classes`, preventing "ghost" tests from running.

8. **Which plugin picks up `CalculatorIT` by default?**  
   Typically Failsafe when configured to run integration tests; Surefire does not include `*IT` by default.

9. **Are JUnit 5 `@Nested` tests completely ignored just because Surefire excludes `**/*$*`?**  
   No. JUnit can discover nested tests through the enclosing test class already selected by Surefire.

10. **Does a successful `-Dtest=CalculatorSpec` run mean `mvn test` without filters will automatically run that class?**  
    No. `-Dtest` selects the class for the current run only; it does not change default naming.

11. **Should you set `**/*.java` as an include pattern to "make sure no test is missed"?**  
    No. It scans too broadly, does not guarantee those classes contain test methods, and can cause the provider to pick up helper classes.

12. **Why should CI check actual executed test counts instead of only `BUILD SUCCESS`?**  
    Because naming, excludes, filters, skip flags, or engines can let a build succeed with an empty suite or many missing tests.

## 22. Official references

- [Apache Maven Surefire Plugin — Inclusions and Exclusions of Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html) — the four default includes, custom includes/excludes, Ant-style and regex.
- [Apache Maven Surefire Plugin — Using JUnit 5 Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html) — JUnit Jupiter/TestEngine, class selection, nested classes, and JUnit tags.
- [Apache Maven Surefire Plugin — surefire:test Parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html) — `failIfNoTests`, `failIfNoSpecifiedTests`, `includes`, `excludes`, and the `test` property.
- [Apache Maven Surefire Plugin — Running a Single Test](https://maven.apache.org/surefire/maven-surefire-plugin/examples/single-test.html) — `-Dtest`, wildcards, and method selection.
- [Apache Maven Failsafe Plugin — Inclusions and Exclusions of Tests](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html) — `IT*`, `*IT`, `*ITCase`.
- [Apache Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html) — binding `integration-test` and `verify`.
- [Apache Maven Surefire Plugin — Examples](https://maven.apache.org/surefire/maven-surefire-plugin/examples/) — reporting, classpath, providers, JUnit Platform, and filtering.
- [JUnit 5 User Guide — Writing Tests](https://docs.junit.org/5.11.4/user-guide/) — `@Test`, `@Disabled`, `@Nested`, test classes, and test discovery.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — `test-compile`, `test`, and `verify` in the lifecycle.

**Conclusion:** Surefire by default scans classes named **`Test*`, `*Test`, `*Tests`, or `*TestCase`**. **Compilable test code with `@Test` does not mean Surefire will run it automatically.** Name classes per convention or configure explicit includes, verify the JUnit engine discovers test methods, check `target/surefire-reports`, and enable `failIfNoTests` on modules required to have tests. In CI, verify **actual executed test counts** to prevent a "green" build whose test suite failed to do its job.
