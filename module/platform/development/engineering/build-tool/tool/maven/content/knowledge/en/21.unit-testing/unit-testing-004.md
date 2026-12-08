# Selecting a Unit Test Class or Method with -Dtest in Maven

## 1. Why select a single test instead of always running the entire suite?

When a Java project has many test classes, a normal `mvn test` runs all tests within the scope of the Maven Surefire Plugin. While fixing a small bug, a developer often wants to run a single class like `CalculatorTest`, or narrow down to the exact method `addsNumbers`, to verify quickly whether a change works.

With Maven Surefire, the direct approach is:

~~~bash
mvn "-Dtest=CalculatorTest" test
mvn "-Dtest=CalculatorTest#addsNumbers" test
~~~

The first command selects a class; the second selects one method by Java name. Both still invoke the Maven `test` lifecycle phase. This filter affects **which tests Surefire executes**, rather than forcing Maven to compile only one Java file.

This lesson explains the full lifecycle of a `-Dtest` command: class and method syntax, multi-target/pattern selection, JUnit 5 specifics, quoting in Bash/PowerShell/CMD, reading Surefire Reports, missing-test errors, differences from skip flags, multi-module issues, and the boundary with Failsafe integration tests.

### What you will learn

1. `-Dtest=ClassName` and `-Dtest=ClassName#methodName` syntax.
2. The role of Surefire Plugin and differences among the `test` phase, `surefire:test` goal, Java class, and JUnit method.
3. Using `*`, `?`, commas, and `+` in provider-supported cases.
4. Running an exact class or method using a fully qualified package name.
5. Inspecting `Tests run`, `Failures`, `Errors`, and `Skipped` counts.
6. Handling `No tests matching pattern`, test compilation failures, and skipped selections.
7. Combining `-Dtest` with reactor `-pl`/`-am` without masking unexecuted tests.
8. Guidelines for selective testing during development vs. full regression in CI.

The lesson runs on Maven **3.9.x**, JDK **17+**, Maven Surefire Plugin **3.5.4**, and JUnit Jupiter **5.11.4**. Versions are pinned for reproducibility, not as a claim that they are always the latest.

## 2. Where do the Maven test lifecycle and Surefire operate?

With standard `jar` packaging:

~~~text
src/main/java
     |
     v
compile        -> target/classes
     |
src/test/java
     |
     v
test-compile   -> target/test-classes
     |
     v
test           -> maven-surefire-plugin:test
                    |
                    +-- scan test classes and select matching tests
                    +-- apply -Dtest if provided
                    +-- run via JUnit Platform/Jupiter
                    +-- write target/surefire-reports
~~~

Three distinct items:

| Component | Meaning |
| --- | --- |
| `mvn test` | Invokes Maven lifecycle phase `test`; Maven runs preceding phases |
| `mvn surefire:test` | Invokes the Surefire goal directly; does not automatically compile newly edited main/test sources |
| `-Dtest=CalculatorTest` | Maven user property named `test`, read by Surefire as a test selection parameter |

`-Dtest` does not rename Java classes, edit source files, alter a dependency's `<scope>test</scope>`, nor act as a Java JVM option to enable JUnit. Maven passes this property to the Surefire goal.

### 2.1. Which file names does Surefire recognize by default?

When `includes`/`excludes` are not configured and `-Dtest` is omitted, Surefire uses common default patterns:

~~~text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
~~~

For example, `CalculatorTest.java`, `LabelTest.java`, `TestCalculator.java`, `AllMathTests.java`, and `CalculatorTestCase.java` typically match. A class named `CalculatorChecks.java` does not match these patterns merely by containing `@Test`. You can rename the class per convention or configure appropriate inclusions.

With `-Dtest`, Surefire uses your specified pattern to select tests and overrides normal `includes/excludes` parameters for that selection. Do not assume this bypasses all JUnit Platform rules such as `@Disabled`, tag filtering, or conditional execution.

### 2.2. Surefire is not JUnit

JUnit Jupiter provides `@Test` annotations and assertions. Maven Surefire Plugin is the tool that executes tests during the Maven lifecycle. Thus the POM needs:

- JUnit Jupiter in `<dependencies>`, scope `test`.
- Surefire in `<build><plugins>` with a controlled version.

If you declare JUnit but use an outdated Surefire version or lack a suitable provider, tests may not be discovered or executed properly. If you declare Surefire without putting JUnit on the test classpath, test sources using `org.junit.jupiter.api.Test` will fail to compile.

## 3. Java 17 sample project: 2 classes, 6 test methods

The lab uses two test classes with explicit method names and no overloading, nesting, or parameterization. That makes it possible to predict the **exact test count** for each selection command.

Directory tree:

~~~text
test-selection-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/selection/
    │   └── Calculator.java
    └── test/java/vn/example/selection/
        ├── CalculatorTest.java
        └── LabelTest.java
~~~

Requires Maven 3.9.x, JDK 17+, and a repository able to download dependencies/plugins on the first run. All commands in subsequent sections run from `test-selection-demo` unless stated otherwise.

### 3.1. Complete pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>test-selection-demo</artifactId>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.selection.Calculator</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Explanation:

- `maven.compiler.release=17` targets Java 17; it does not install a JDK, so `mvn -version` must still point to a suitable JDK.
- `junit-jupiter` supplies components to compile and run JUnit Jupiter tests, without entering the normal application runtime classpath.
- Maven Surefire Plugin 3.5.4 executes JUnit 5 tests via the corresponding JUnit Platform provider.
- The JAR Plugin writes the `Main-Class` manifest entry. The main example has no external runtime dependencies, so `java -jar` works without a fat JAR.
- `includes`, `excludes`, and skip flags are intentionally omitted. The goal is to measure the isolated effect of `-Dtest`.

### 3.2. Production code: Calculator.java

File `src/main/java/vn/example/selection/Calculator.java`:

~~~java
package vn.example.selection;

import java.util.Locale;
import java.util.Objects;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }

    public static int divide(int numerator, int denominator) {
        return numerator / denominator;
    }

    public static String normalize(String text) {
        return Objects.requireNonNull(text, "text")
                .trim()
                .toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println("sum=" + add(2, 3));
        System.out.println("label=" + normalize(" maven "));
    }
}
~~~

The application uses JDK APIs: `Math.addExact`, integer division, `Objects.requireNonNull`, and `Locale.ROOT`. It does not need JUnit to run `main`. **Exact** stdout of the program:

~~~text
sum=5
label=MAVEN
~~~

These lines are not printed automatically by Surefire when running tests. We will run `java` separately later to verify.

### 3.3. First test class: CalculatorTest.java

File `src/test/java/vn/example/selection/CalculatorTest.java`:

~~~java
package vn.example.selection;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void addsNegativeNumbers() {
        assertEquals(-1, Calculator.add(2, -3));
    }

    @Test
    void dividesNumbers() {
        assertEquals(3, Calculator.divide(9, 3));
    }

    @Test
    void rejectsDivisionByZero() {
        assertThrows(ArithmeticException.class,
                () -> Calculator.divide(1, 0));
    }
}
~~~

There are exactly **4** `@Test` methods:

~~~text
CalculatorTest
├── addsNumbers
├── addsNegativeNumbers
├── dividesNumbers
└── rejectsDivisionByZero
~~~

JUnit Jupiter permits package-private test classes and methods; `public` is not required here. The methods are order-independent, not marked `@Disabled`, not overloaded, and not parameterized.

### 3.4. Second class: LabelTest.java

File `src/test/java/vn/example/selection/LabelTest.java`:

~~~java
package vn.example.selection;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class LabelTest {
    @Test
    void normalizesInput() {
        assertEquals("MAVEN", Calculator.normalize(" maven "));
    }

    @Test
    void rejectsNullInput() {
        assertThrows(NullPointerException.class,
                () -> Calculator.normalize(null));
    }
}
~~~

This class has exactly **2** tests. Project total: **4 + 2 = 6**.

### 3.5. Run all tests to establish a baseline

~~~bash
java -version
mvn -version
mvn clean test
~~~

With the three Java files, valid POM, JDK 17+, and downloadable dependencies/plugins, the expected outcome is:

~~~text
Tests run: 6, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

This is an **expected summary**, not a verbatim Maven log. The console may print per-class results before the final total.

Outputs to expect:

~~~text
target/
├── classes/vn/example/selection/Calculator.class
├── test-classes/vn/example/selection/CalculatorTest.class
├── test-classes/vn/example/selection/LabelTest.class
└── surefire-reports/
    ├── TEST-vn.example.selection.CalculatorTest.xml
    └── TEST-vn.example.selection.LabelTest.xml
~~~

Surefire can also generate `*.txt` files. Use `mvn clean test` so leftover reports in `target` do not cause confusion.

### 3.6. Running Java main, not running tests

~~~bash
java -cp target/classes vn.example.selection.Calculator
~~~

Stdout:

~~~text
sum=5
label=MAVEN
~~~

If you want to verify the JAR:

~~~bash
mvn package
java -jar target/test-selection-demo-1.0.0.jar
~~~

The output remains the two lines above. `mvn package` passes through the `test` phase and executes tests per current config; `java -jar` is what invokes `main`.

## 4. Selecting one test class

The most common syntax:

~~~bash
mvn "-Dtest=CalculatorTest" test
~~~

Surefire selects `CalculatorTest`, runs its four `@Test` methods, and skips executing the two methods of `LabelTest`. Expected counts in a clean run:

~~~text
Tests run: 4, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

No `.java` or `.class` extension is needed. The simple class name suffices when there is no ambiguous duplicate name across the project. You can also specify the fully qualified name with package:

~~~bash
mvn "-Dtest=vn.example.selection.CalculatorTest" test
~~~

In this example it also selects four methods. Using the fully qualified class name is especially helpful when multiple packages contain classes named `CalculatorTest`.

Another option:

~~~bash
mvn "-Dtest=LabelTest" test
~~~

Expected result:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

**Do not confuse a test class with a main class.** `java vn.example.selection.CalculatorTest` is not how you run JUnit `@Test` methods, because that class has no `public static void main`. Run it with Maven Surefire or a configured JUnit Platform runner.

## 5. Selecting a single method with #

Core syntax:

~~~bash
mvn "-Dtest=CalculatorTest#addsNumbers" test
~~~

Reading the command:

~~~text
-Dtest=CalculatorTest#addsNumbers
       |              |
       |              +-- Java method named addsNumbers
       +----------------- test class CalculatorTest
~~~

With the sample POM and regular methods, **one test** is expected to execute:

~~~text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

Try selecting another method:

~~~bash
mvn "-Dtest=CalculatorTest#rejectsDivisionByZero" test
~~~

`rejectsDivisionByZero` tests the exception of `Calculator.divide(1,0)`; it also has one `@Test`, so one test is expected.

### 5.1. Use the Java method name, not the business function name

In source:

~~~java
@Test
void dividesNumbers() {
    assertEquals(3, Calculator.divide(9, 3));
}
~~~

The test method name is `dividesNumbers`; the production method it calls is `divide`. Therefore:

~~~bash
mvn "-Dtest=CalculatorTest#dividesNumbers" test
~~~

is the right selection. `#divide` **does not automatically** resolve to `#dividesNumbers`. `-Dtest` filters by pattern/name rather than analyzing the English meaning of tests.

### 5.2. Using both package and method

~~~bash
mvn "-Dtest=vn.example.selection.CalculatorTest#addsNumbers" test
~~~

This syntax targets a specific class by its fully qualified name. In the demo, this still runs **1 test**. If a system has identically named test classes in different packages, FQN makes the command easier to review.

### 5.3. Error when mistyping a method name

~~~bash
mvn "-Dtest=CalculatorTest#methodDoesNotExist" test
~~~

No such Java method exists in the sample project. Surefire 3.5.4 defaults to **`failIfNoSpecifiedTests=true`**, so when zero tests match, the build typically fails with "no tests matching pattern were executed" rather than silently succeeding.

Do not add `-Dsurefire.failIfNoSpecifiedTests=false` just to turn the result green. Fix the class/method name and recheck the test count.

## 6. Selecting with wildcards: * and ?

Surefire supports common patterns:

- `*`: matches zero or more characters.
- `?`: matches exactly one character.

Examples:

~~~bash
mvn "-Dtest=*Test" test
~~~

In the demo project, `*Test` matches both `CalculatorTest` and `LabelTest`, yielding **6 tests**.

~~~bash
mvn "-Dtest=Calc*Test" test
~~~

In the demo, only `CalculatorTest` matches, yielding **4 tests**.

### 6.1. Wildcards on method names

~~~bash
mvn "-Dtest=CalculatorTest#adds*" test
~~~

The two methods:

~~~text
addsNumbers
addsNegativeNumbers
~~~

both start with `adds`. With a compatible Surefire/JUnit Jupiter provider and these simple `@Test` methods, **2 tests** are expected.

Another pattern:

~~~bash
mvn "-Dtest=CalculatorTest#rejects*" test
~~~

Selects `rejectsDivisionByZero`: **1 test**.

`?` is useful when class or method names differ by a single character. It is not a free-form semantic wildcard; the pattern must match strings according to Surefire's rules.

### 6.2. Always quote patterns in the terminal

Do not rely on the shell to leave `*` or `?` untouched. Pass the entire property as a single argument:

~~~bash
mvn "-Dtest=CalculatorTest#adds*" test
~~~

Bash, PowerShell, and CMD have quoting differences (see Section 13). Quotes ensure Surefire, rather than the shell, receives and interprets the pattern.

## 7. Multiple classes and methods in one value

### 7.1. Selecting two classes with a comma

~~~bash
mvn "-Dtest=CalculatorTest,LabelTest" test
~~~

Surefire reads both class names in one `test` property. In the demo project, the two classes total **6 tests**.

You can also combine names and wildcards:

~~~bash
mvn "-Dtest=Calc*Test,LabelTest" test
~~~

For the demo's two classes, the result is still **6 tests**. In a larger project with more classes matching `Calc*Test`, the count may be higher; inspect Surefire reports rather than relying on sample counts.

### 7.2. Selecting two methods in the same class

Surefire's method combination syntax uses `+`, for example:

~~~bash
mvn "-Dtest=CalculatorTest#addsNumbers+dividesNumbers" test
~~~

The intent is to select `addsNumbers` and `dividesNumbers`. With a provider supporting composite selectors, these two regular demo methods yield **2 tests**.

**Compatibility note:** Surefire documentation notes historical differences in composite method expressions across test providers (JUnit 4/TestNG vs. JUnit Platform). When using JUnit Jupiter, parameterized, nested, dynamic tests, or different plugin versions, **verify actual execution in the reports**. Do not assume every selector form behaves identically across all providers.

### 7.3. Selecting one method from each of two different classes

Combined pattern example:

~~~bash
mvn "-Dtest=CalculatorTest#addsNumbers,LabelTest#normalizesInput" test
~~~

The expression targets two methods across two classes. When both selectors are handled by the provider, **2 tests** are expected. If the result differs, check the plugin/provider and run two separate invocations to isolate the cause.

When debugging a single bug, `-Dtest=Class#method` remains the simplest and least ambiguous approach.

### 7.4. Negation patterns and regex

Surefire also provides negation via `!` and regex via `%regex[...]`. These belong to Surefire's pattern parser, not JUnit `@Tag`. For large lists or complex expressions, read the documentation for your **exact Surefire version** before using them.

Example excluding `LabelTest` from classes ending in `Test`:

~~~bash
mvn '-Dtest=*Test,!LabelTest' test
~~~

This command uses safe quoting for **Bash** and usually works in **PowerShell**. On **Windows CMD**, use double quotes:

~~~bat
mvn "-Dtest=*Test,!LabelTest" test
~~~

Interactive Bash can trigger history expansion on `!` in some setups, so avoid putting `!` inside double quotes when that feature is active.

Using negation/regex filters must be paired with checking **the test count and which classes actually ran**; an expression that looks "right" yet selects too few tests is still a risk.

## 8. Command comparison table in the sample project

With the POM from Section 3 and no skipped/disabled tests:

| Command | Selected scope | Expected test count |
| --- | --- | ---: |
| `mvn clean test` | All tests | **6** |
| `mvn "-Dtest=CalculatorTest" test` | CalculatorTest | **4** |
| `mvn "-Dtest=LabelTest" test` | LabelTest | **2** |
| `mvn "-Dtest=CalculatorTest#addsNumbers" test` | One method | **1** |
| `mvn "-Dtest=CalculatorTest#rejectsDivisionByZero" test` | One method | **1** |
| `mvn "-Dtest=*Test" test` | Two classes via pattern | **6** |
| `mvn "-Dtest=Calc*Test" test` | One class via pattern | **4** |
| `mvn "-Dtest=CalculatorTest#adds*" test` | Two methods by prefix | **2** |
| `mvn "-Dtest=CalculatorTest,LabelTest" test` | Two classes | **6** |
| `mvn "-Dtest=CalculatorTest#addsNumbers+dividesNumbers" test` | Two methods | **2** when supported by provider |
| `mvn "-Dtest=CalculatorTest#addsNumbers,LabelTest#normalizesInput" test` | One method per class | **2** when supported by provider |

Numbers in the table are **expected counts from the sample sources**, not simulated output from a learner's machine. After running, the numbers in Surefire reports are the final evidence.

### 8.1. Class vs. method diagram

~~~text
-Dtest=CalculatorTest
       |
       +-- addsNumbers
       +-- addsNegativeNumbers
       +-- dividesNumbers
       +-- rejectsDivisionByZero

-Dtest=CalculatorTest#addsNumbers
       |
       +-- addsNumbers
~~~

With a method selector, Surefire **does not need to edit the Java class** to comment out the other three methods. It simply decides which tests the framework/provider executes in that run.

## 9. Reading Surefire Reports properly

After Surefire runs, reports typically reside in:

~~~text
target/surefire-reports/
~~~

Two common formats:

~~~text
TEST-vn.example.selection.CalculatorTest.xml
vn.example.selection.CalculatorTest.txt
TEST-vn.example.selection.LabelTest.xml
vn.example.selection.LabelTest.txt
~~~

The XML contains attributes representing test/failure/error/skipped counts. A **structural illustration**:

~~~xml
<testsuite name="vn.example.selection.CalculatorTest"
           tests="1"
           failures="0"
           errors="0"
           skipped="0">
    <!-- Surefire generates additional testcase, properties, timing elements... -->
</testsuite>
~~~

This snippet is not a mandatory verbatim layout for every Surefire version. When running `-Dtest=CalculatorTest#addsNumbers`, look for the **corresponding single testcase** and confirm its pass status.

### 9.1. Why use clean when measuring test counts?

If an earlier run executed all six tests and you then run one method without `clean`, files in `surefire-reports` may remain from the previous run. Counting XML files blindly can mislead you.

In verification exercises, run:

~~~bash
mvn clean "-Dtest=CalculatorTest#addsNumbers" test
~~~

Then read the report for that exact run. `clean` removes outputs in `target`; it does not delete the `~/.m2/repository` dependency cache.

### 9.2. BUILD SUCCESS is not enough

`BUILD SUCCESS` does not guarantee **the test you intended to run actually executed** in every configuration. A command with `-DskipTests`, `maven.test.skip=true`, or a configuration that avoids failing when zero tests match can make Maven finish without the desired verification.

Verification checklist:

1. The intended test class/method was selected.
2. `Tests run` matches the expected number.
3. `Failures=0`, `Errors=0`, and `Skipped` was reviewed.
4. Surefire reports belong to the **current run**.
5. No unintended skip flags are active.

## 10. Wrong class or method name: failIfNoSpecifiedTests

Try:

~~~bash
mvn "-Dtest=DoesNotExistTest" test
~~~

There is no `DoesNotExistTest` class in the sample project. Surefire typically reports an error similar to:

~~~text
No tests matching pattern "DoesNotExistTest" were executed!
~~~

The exact message may vary in quoting, pattern wording, or plugin version; this is a **specified-test-not-found error**, not a failed Java test assertion.

Another case:

~~~bash
mvn "-Dtest=CalculatorTest#methodDoesNotExist" test
~~~

This also fails to match the source. Do not add a dummy Java method or alter production code just to satisfy the filter; fix the command with the real test name or inspect the actual class/method in source.

### 10.1. Default failIfNoSpecifiedTests=true

Surefire Plugin has the user property:

~~~text
surefire.failIfNoSpecifiedTests
~~~

Its default value is **true**. This is a safe default: a typo in a selector will not silently turn CI green.

You can disable it when there is a genuine reason:

~~~bash
mvn "-Dtest=CalculatorTest" "-Dsurefire.failIfNoSpecifiedTests=false" test
~~~

However, disabling the error **neither creates tests** nor confirms a method ran. You still need to inspect `Tests run` and reports. In the single-module demo project, there is usually **no reason** to turn this option off.

### 10.2. Difference from failIfNoTests

| Configuration | Purpose | Surefire 3.5.4 default |
| --- | --- | --- |
| `surefire.failIfNoSpecifiedTests` | No test matches `-Dtest` | `true` |
| `failIfNoTests` | General case where no tests are found to run | `false` |

These two parameters are not synonymous. When encountering a "No tests matching" error, first verify the `-Dtest` spelling and target module rather than turning both checks off.

## 11. Filtering test execution does not filter test compilation

With the command:

~~~bash
mvn "-Dtest=CalculatorTest#addsNumbers" test
~~~

The Maven lifecycle still executes:

~~~text
compile       -> compiles src/main/java
test-compile  -> compiles src/test/java
test          -> Surefire executes addsNumbers
~~~

If `LabelTest.java` has a syntax error, `test-compile` can fail **before** Surefire is invoked, even though you selected a method in `CalculatorTest`.

For example, if `LabelTest.java` has a call missing a closing parenthesis, the compiler rejects the build. `-Dtest` does not tell the Java compiler to "ignore unselected classes." Fix source/test compilation issues first.

Similarly:

- Syntax error in `Calculator.java` → fails `compile`.
- Unable to download `junit-jupiter` → dependency resolution / test classpath error.
- Selected method has a failing assertion → fails `surefire:test`.
- Selecting a non-existent method → Surefire error for no matching specified tests.

**That is why `-Dtest` is not a fix for arbitrary build failures.**

## 12. Do not combine skip flags with test selection

Related flags:

| Flag | Typical effect |
| --- | --- |
| `-Dtest=CalculatorTest` | Surefire selects the test class to execute |
| `-DskipTests` | Skips **executing** tests, usually still compiles tests |
| `-Dmaven.test.skip=true` | Skips both **compiling and executing** tests in supporting plugins |

For example, this command contradicts its own goal:

~~~bash
mvn "-Dtest=CalculatorTest#addsNumbers" -DskipTests test
~~~

You selected a test while simultaneously instructing Maven to skip running tests. If Maven prints `BUILD SUCCESS`, you must not conclude `addsNumbers` passed.

Also check CI configs, Maven profiles, and `.mvn/maven.config` in case scripts inject default flags implicitly.

### 12.1. Disabled tests can still be skipped

A method with:

~~~java
@Disabled("Temporary")
@Test
void sampleMethod() {
    // ...
}
~~~

This is an **illustrative snippet**, not part of the runnable source in Section 3, and requires importing `org.junit.jupiter.api.Disabled`. When JUnit marks a method `@Disabled`, the `-Dtest` selector will not force it to run. Reports may record it as skipped.

## 13. Shell quoting: Bash, PowerShell, and Windows CMD

Characters like `#`, `*`, `?`, `!`, `,`, and `+` can be interpreted specially by the shell. Quote the entire `-Dtest=...` argument as a single token.

### 13.1. Bash or Zsh

~~~bash
mvn '-Dtest=CalculatorTest#addsNumbers' test
mvn '-Dtest=CalculatorTest#adds*' test
mvn '-Dtest=*Test,!LabelTest' test
~~~

Single quotes in Bash preserve contents literally without variable interpolation. This is especially safe for `!` in interactive Bash when history expansion is enabled.

### 13.2. Windows PowerShell

~~~powershell
mvn '-Dtest=CalculatorTest#addsNumbers' test
mvn '-Dtest=CalculatorTest#adds*' test
mvn '-Dtest=CalculatorTest,LabelTest' test
~~~

PowerShell single-quoted strings preserve special characters verbatim. If you run via a wrapper script, still verify that the wrapper forwards arguments accurately.

### 13.3. Windows CMD

~~~bat
mvn "-Dtest=CalculatorTest#addsNumbers" test
mvn "-Dtest=CalculatorTest#adds*" test
mvn "-Dtest=CalculatorTest,LabelTest" test
~~~

CMD uses **double quotes** to group an argument; do not copy Bash single quotes and assume CMD strips them the same way.

### 13.4. Common portable form for simple selections

~~~bash
mvn "-Dtest=CalculatorTest#addsNumbers" test
~~~

This command works across common shells for examples without `!` or characters needing extra escaping. For regex or complex CLI expressions, use quoting tailored to your **actual execution environment** rather than treating one template as universal.

## 14. Advanced JUnit 5: DisplayName, Parameterized, and Nested

The main examples use regular `@Test` methods selected by Java name. Real test suites may involve:

### 14.1. @DisplayName does not change the method name

~~~java
@DisplayName("Add numbers")
@Test
void addsNumbers() {
    assertEquals(5, Calculator.add(2, 3));
}
~~~

This is a **replacement snippet for one method in `CalculatorTest`**, not a full file. You must import `org.junit.jupiter.api.DisplayName` to use it. CLI selection still uses the **Java method name**:

~~~bash
mvn "-Dtest=CalculatorTest#addsNumbers" test
~~~

Do not use `"Add numbers"` as the method name after `#`.

### 14.2. One method can produce multiple test invocations

`@ParameterizedTest` and `@RepeatedTest` can generate multiple runs from **a single Java method**. Selecting `Class#method` does not always equal "one testcase" in the report.

`@TestFactory` creates dynamic tests at runtime. `@Nested` organizes a tree of nested test classes whose names and discovery differ from top-level classes. These forms depend on how the JUnit Platform provider executes them and handles filter expressions; do not apply the simple 1/2/4/6 counts from the demo project to them.

If Java methods are overloaded with the same name, a name-only pattern may match multiple cases; consult Surefire/JUnit provider docs for your version and check XML reports to confirm the selector worked as intended.

### 14.3. @Tag and -Dtest are two separate selection layers

JUnit 5 provides `@Tag("fast")`/`@Tag("slow")` for semantic test classification. Surefire has separate group/tag options such as `groups` and `excludedGroups` for JUnit Platform. `-Dtest`, by contrast, is a **filter by class/method name**.

Do not mistake `-Dtest=fast` for "run every JUnit test tagged fast." If you need stable test groups for CI, use tags and configuration per project conventions; if you need to run a single method while debugging, use `Class#method`.

## 15. Multi-module projects: -pl, -am, and the no-specified-tests risk

Suppose the reactor is:

~~~text
company-parent/
├── pom.xml
├── domain/
│   └── pom.xml
├── service/
│   └── pom.xml
└── api/
    └── pom.xml
~~~

Only the `service` module contains `CalculatorTest`. If you run from root:

~~~bash
mvn "-Dtest=CalculatorTest" test
~~~

the `test=CalculatorTest` property is passed to Surefire across **multiple modules**. Other modules without `CalculatorTest` can fail because of `failIfNoSpecifiedTests=true`.

### 15.1. Selecting a module with -pl

When the module's `artifactId` is `service`, run:

~~~bash
mvn -pl :service "-Dtest=CalculatorTest" test
~~~

`-pl` selects the reactor module; `-Dtest` selects tests inside that module. However, if the module has internal dependencies not yet built/installed, Maven may fail to resolve artifacts.

### 15.2. -am pulls dependency modules into the build

~~~bash
mvn -pl :service -am "-Dtest=CalculatorTest" test
~~~

`-am` (also make) adds modules that `service` depends on into the reactor. Those modules may receive the same `-Dtest` value and lack the specified class, leading to a no-matching-tests error.

In special cases you might use:

~~~bash
mvn -pl :service -am "-Dtest=CalculatorTest" "-Dsurefire.failIfNoSpecifiedTests=false" test
~~~

**Not recommended as sufficient QA by itself**: it can hide the fact that `service` also failed to select `CalculatorTest` due to a typo. You must inspect **`service`'s report** to confirm at least one test with the expected name actually ran.

Another option is to build/install dependency modules earlier in the pipeline, then run `-pl :service` alone (without `-am`) so other modules do not receive the test filter. Make sure dependency artifacts come from the current build rather than stale JARs.

### 15.3. Distinguish three decisions

- `-pl`: which module is selected.
- `-am`: which upstream dependency modules are also built.
- `-Dtest`: which test class/method Surefire selects **inside each module executing the goal**.

Do not use `-Dtest` alone to replace module selection; they operate at two different layers.

## 16. Maven Surefire and Maven Failsafe do not share the same parameter

The two plugins typically split responsibilities as follows:

| Plugin | Purpose | Phase | Selection parameter |
| --- | --- | --- | --- |
| Maven Surefire Plugin | Unit tests | `test` | `-Dtest=...` |
| Maven Failsafe Plugin | Integration tests | `integration-test` and `verify` when configured | `-Dit.test=...` |

Runnable project example:

~~~bash
mvn "-Dtest=CalculatorTest#addsNumbers" test
~~~

Example **illustrating Failsafe syntax only** — not runnable with the sample POM because `DatabaseIT` does not exist and Failsafe is not configured:

~~~bash
mvn "-Dit.test=DatabaseIT" verify
~~~

Do not pass `-Dtest=DatabaseIT` expecting Failsafe to filter integration tests. Conversely, `-Dit.test=CalculatorTest` does not control Surefire in this lesson.

### 16.1. Direct goal invocation may use stale output

~~~bash
mvn surefire:test "-Dtest=CalculatorTest"
~~~

This goal invocation **does not guarantee `test-compile` ran in the same command**. If test sources were just edited while `target/test-classes` is old, results may not reflect the new code.

While learning or troubleshooting, prefer:

~~~bash
mvn clean "-Dtest=CalculatorTest" test
~~~

The phase command runs compilation steps up to `test`, with `clean` clearing stale artifacts.

## 17. Common errors and diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `No tests matching pattern` | Wrong class/method/package, wrong module | Check actual source, try `-Dtest=Class` first, inspect reports |
| Selecting one method fails `testCompile` | Another test file has a Java syntax error | Fix source; `-Dtest` filters **execution**, not compilation |
| Maven prints `BUILD SUCCESS`, `Tests run: 0` | Skip flags or config ignoring zero tests | Check skip flags, Surefire report, `failIfNoSpecifiedTests` |
| `-Dtest=CalculatorTest#divide` not found | Actual Java method name is `dividesNumbers` | Use `#dividesNumbers` or a matching pattern |
| Method runs multiple times | Parameterized/repeated tests or broad pattern match | Check JUnit annotations and XML report |
| Class missing from default suite | File name does not match include patterns | Name `*Test`/`*Tests` or configure includes |
| Test marked `@Disabled` | JUnit skips it even though class is selected | Check skipped count and JUnit conditions |
| Pattern containing `!` or `*` gets mangled | Shell history expansion, globbing, or quoting | Quote the entire argument per shell rules |
| CI uses `-DskipTests` | Surefire does not execute | Remove skip flag when tests are meant to run |
| Reactor upstream module fails with no tests | `-am` passes the same property to multiple modules | `-pl`/build artifacts properly; only disable fail flag conditionally |
| `mvn surefire:test` misses new code | Compile/`testCompile` did not run | Run lifecycle `mvn test` |
| Report still has XML for unselected class | Old files in `target` | Clean build and verify timestamps/logs |
| JUnit 5 test does not run | Invalid plugin/provider/engine | Check JUnit Jupiter dependency and Surefire version |
| Maven fails to download Surefire/JUnit | Repository/mirror/proxy/credentials issue | Diagnose dependency resolution rather than tweaking filters |
| Integration test does not run | Managed by Failsafe, not Surefire | Use `-Dit.test` and corresponding phase/goal |
| Running one method and claiming full suite passed | Scope is far too narrow | Run full `mvn test`/CI regression before release |

### 17.1. Six-step troubleshooting workflow

1. Read the exact CLI command, shell, project directory, `-pl/-am` options, and any skip flags.
2. Identify the Java package, class name, method name, annotations, and module containing the test.
3. Verify the module's plugin/version/test framework from the POM/effective POM when needed.
4. Distinguish the failing phase: `compile`, `test-compile`, Surefire goal, or test assertion.
5. Run the class first with `-Dtest=Class`, then narrow to `Class#method`.
6. Read Surefire Reports from the **fresh run**, check counts/skips/failures/errors, and run the full suite after fixing.

Do not fix a failing build by disabling `failIfNoSpecifiedTests` globally. Doing so easily lets a mistyped selector report success.

## 18. Using -Dtest in development and CI

### 18.1. Practical development loop

When fixing a function:

1. Run the bug-reproducing method: `-Dtest=CalculatorTest#addsNumbers`.
2. Once the fix passes, run all of `CalculatorTest` to widen scope.
3. Run `mvn test` without `-Dtest` to catch regressions in other classes.
4. Run integration tests and project-required CI checks before merging or releasing.

This is a **fast feedback, then widen** strategy. `-Dtest` does not replace regression testing.

### 18.2. Recording commands and test counts in CI

A fast-feedback job might use `-Dtest`, whereas pre-merge verification jobs must make their scope explicit. Record:

- Maven/JDK and Surefire versions.
- Exact Maven command and selector used.
- Module selection `-pl/-am`.
- `Tests run, Failures, Errors, Skipped`.
- Surefire reports and build timestamp.
- Any flags that alter test scope.

`BUILD SUCCESS` on a single filtered test does not prove all system tests passed.

### 18.3. When to use another mechanism

If a group of tests needs to run regularly under a CI policy, consider `includes/excludes`, JUnit `@Tag`, Maven profiles, or separate test modules. `-Dtest` is ideal for **temporary targeted selection**, not as a long, hard-to-review pattern string acting as an official QA gate without test-count verification.

## 19. End-of-lesson exercises

### Exercise A — Baseline

Build the project from Section 3 and run `mvn clean test`. Verify **6 tests PASS** via logs and XML reports. Note both class names `CalculatorTest` and `LabelTest`.

### Exercise B — Class selection

~~~bash
mvn clean "-Dtest=CalculatorTest" test
~~~

Predict **4 tests**. Explain why `LabelTest.java` is still compiled even though its two methods are not executed by Surefire.

### Exercise C — Method selection

~~~bash
mvn clean "-Dtest=CalculatorTest#addsNumbers" test
~~~

Predict **1 test**. Locate the report and prove `addsNumbers` ran.

### Exercise D — Method pattern

~~~bash
mvn clean "-Dtest=CalculatorTest#adds*" test
~~~

List the two matching methods. Verify the count **2** on the demo.

### Exercise E — Two classes

~~~bash
mvn clean "-Dtest=CalculatorTest,LabelTest" test
~~~

Explain why a comma in the property specifies multiple patterns. Expected result in the example is **6 tests**.

### Exercise F — Testing failure

In a **copy of the practice project**, change the expected result in `CalculatorTest.addsNumbers` to `6`. Run that method alone and observe `Failures: 1`. Restore `5` and re-run. Distinguish an assertion failure from a test-not-found error.

### Exercise G — Missing method

~~~bash
mvn "-Dtest=CalculatorTest#methodDoesNotExist" test
~~~

Observe the "no tests matching" error. Why shouldn't you use `surefire.failIfNoSpecifiedTests=false` just to turn the result green?

### Exercise H — Test compilation

Temporarily introduce a Java syntax error in `LabelTest.java` and run method `CalculatorTest#addsNumbers`. Predict the failing phase; explain why `-Dtest` does not skip `test-compile`.

### Exercise I — Shells

Rewrite the command selecting `CalculatorTest#addsNumbers` for Bash, PowerShell, and CMD. Try `*Test` and explain why arguments must be quoted.

### Exercise J — Reactor

Suppose only the `service` module contains `CalculatorTest`. Write the `-pl :service` command, then analyze the risk of adding `-am`. If enabling `surefire.failIfNoSpecifiedTests=false`, what else must you verify?

### Exercise K — Distinguishing integration tests

A project has `DatabaseIT` managed by Failsafe. What is the corresponding test selection syntax? Why isn't Surefire's `-Dtest` a general substitute for `-Dit.test`?

### Exercise L — Release workflow

You just fixed a bug in `Calculator.add`. Propose a verification sequence: one method → one class → full unit suite → integration/CI. At which step should `-Dtest` be dropped, and why?

## 20. Summary checklist

- [ ] Know the exact test class/method and package in Java source.
- [ ] Run `mvn "-Dtest=ClassName" test` to select a **class**.
- [ ] Run `mvn "-Dtest=ClassName#methodName" test` to select a **method**.
- [ ] Quote arguments appropriately for your shell when using `#`, `*`, `?`, `+`, `,`, or `!`.
- [ ] Remember `-Dtest` filters **test execution**, not which files get compiled.
- [ ] Distinguish Surefire from JUnit Jupiter and Failsafe.
- [ ] Do not pass `-DskipTests`/`maven.test.skip=true` when trying to verify tests ran.
- [ ] Do not silently disable `failIfNoSpecifiedTests` to hide a mistyped name.
- [ ] Read Surefire reports from the current run, not stale files.
- [ ] In multi-module builds, control `-pl`, `-am`, and verify test counts in the right module.
- [ ] Run the full regression suite before merging or releasing per project policy.

**Conclusion:** `-Dtest` is a powerful filter for shortening the Java/Maven feedback loop. `Class#method` targets a single method precisely, but its verification value holds only when **the right test actually executed and was recorded in Surefire Reports**. After fixing an issue, expand test scope appropriately rather than equating a single PASS with the entire system passing.

## 21. Official references

- [Maven Surefire Plugin 3.5.4 — surefire:test](https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/test-mojo.html): `test`, `failIfNoSpecifiedTests`, patterns, and goal options.
- [Maven Surefire — Running a Single Test](https://maven.apache.org/surefire/maven-surefire-plugin/examples/single-test.html): selecting a single class, single method, and multiple patterns.
- [Maven Surefire — Using JUnit 5 Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html): JUnit Jupiter engine support and class discovery rules.
- [Maven Surefire 3.5.4 — Inclusions and Exclusions](https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/examples/inclusion-exclusion.html): default include patterns and `includes/excludes`.
- [Maven Surefire — Introduction](https://maven.apache.org/surefire/maven-surefire-plugin/): the `test` phase, Surefire Reports, and `surefire:test` goal.
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): difference between invoking a phase and a goal.
- [Maven Failsafe — Running a Single Test](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/single-test.html): `it.test` for integration tests.
