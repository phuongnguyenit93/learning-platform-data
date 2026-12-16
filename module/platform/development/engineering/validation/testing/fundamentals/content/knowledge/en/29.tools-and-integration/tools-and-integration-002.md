# From a Small Java Check to a JUnit Test

## 1. From Running a Manual Check to a Manageable Test

Suppose the Booking API needs to validate a booking time range. A valid range must have an end time after its start time. A team could write a small Java program, call the validation function with a few values, and print the results. This quickly confirms a hypothesis, but as the number of cases grows, the team needs a mechanism that can discover tests, run them repeatedly, report clear expected and actual values, manage pre- and post-test data, and integrate with the build.

JUnit is a testing framework for Java. With JUnit Jupiter, authors declare tests using annotations such as `@Test` and verify outcomes with assertions. A test runner discovers the declared tests, executes them, and aggregates the results for developers or CI.

This lesson follows a reproducible progression:

1. Write a minimal manual Java check.
2. Recognize the limitations of a hand-rolled checking program.
3. Convert the same behavior to JUnit Jupiter.
4. Use assertions to express expected values clearly.
5. Organize setup and teardown along the test lifecycle.
6. Understand test discovery, naming rules, and failure reporting.
7. Make tests deterministic so results are reproducible.
8. Run tests via Maven or Gradle and integrate them into the build workflow.

After this lesson, you will be able to write and run a Java check without a framework; convert that check into a JUnit Jupiter test; choose appropriate assertions; explain Arrange–Act–Assert and the test lifecycle; organize test classes for reliable runner discovery; read failure output; name tests after behavior; make tests deterministic; and run tests with a build tool.

The running example uses Java 17, JUnit Jupiter 5, and a booking time-range validator class. Configuration versions are stable illustrative examples; real projects must follow the versions managed by the team.

## 2. Preparing a Small Java Example

### 2.1. Identifying the Behavior to Verify

Assumed business rules:

- Both start and end times must be present.
- The end time must be after the start time.
- Equal endpoints or an end time before the start time are invalid.

This is a pure function: its output depends solely on its two inputs, without reading files, calling the network, querying a database, or depending on the system clock. It is therefore well suited for starting with a small unit test.

### 2.2. Writing the Class Under Test

Create `BookingTimeValidator.java`:

~~~java
package com.example.booking;

import java.time.Instant;

public final class BookingTimeValidator {

    public boolean isValid(Instant start, Instant end) {
        return start != null
                && end != null
                && end.isAfter(start);
    }
}
~~~

The method returns `true` when both timestamps exist and `end` is after `start`. It does not throw an exception on `null` inputs; the current rule treats those cases as invalid.

### 2.3. Writing a Manual Check Program

Create `BookingTimeValidatorManualCheck.java`:

~~~java
package com.example.booking;

import java.time.Instant;

public final class BookingTimeValidatorManualCheck {

    public static void main(String[] args) {
        BookingTimeValidator validator = new BookingTimeValidator();

        Instant start = Instant.parse("2026-05-10T09:00:00Z");
        Instant later = Instant.parse("2026-05-10T10:00:00Z");
        Instant same = Instant.parse("2026-05-10T09:00:00Z");
        Instant earlier = Instant.parse("2026-05-10T08:00:00Z");

        check(true, validator.isValid(start, later), "later end");
        check(false, validator.isValid(start, same), "same end");
        check(false, validator.isValid(start, earlier), "earlier end");
        check(false, validator.isValid(null, later), "null start");
        check(false, validator.isValid(start, null), "null end");

        System.out.println("All manual checks passed.");
    }

    private static void check(
            boolean expected,
            boolean actual,
            String scenario
    ) {
        if (expected != actual) {
            throw new AssertionError(
                    scenario
                            + ": expected " + expected
                            + " but was " + actual
            );
        }
    }
}
~~~

The `check` method compares `expected` with `actual`. If they differ, it throws an `AssertionError` and the program exits with an error. If all checks pass, the final confirmation line is printed.

### 2.4. Compiling and Running

From the root directory of the example, compile both files into the `out` directory:

~~~shell
javac -d out src/main/java/com/example/booking/BookingTimeValidator.java src/test/java/com/example/booking/BookingTimeValidatorManualCheck.java
~~~

Then run the class containing `main`:

~~~shell
java -cp out com.example.booking.BookingTimeValidatorManualCheck
~~~

Expected output:

~~~text
All manual checks passed.
~~~

If you modify an expected value or the implementation so one case fails, the program throws an `AssertionError`. The stack trace pinpoints the failure location and the message created by `check`.

### 2.5. What Did the Manual Check Accomplish?

This approach has clear value:

- It runs immediately with just the JDK.
- It clearly shows input, expected, and actual values.
- It requires no framework dependencies.
- It is useful for trying out a small function or conducting a quick investigation.

However, the author has to build everything manually: grouping tests, discovery, recording multiple failures, setup/teardown, reporting, test filtering, and build integration. As a project grows, this hand-rolled infrastructure easily turns into an inconsistent mini-framework.

## 3. Why Use JUnit?

### 3.1. A Framework Standardizes How Tests Are Declared

JUnit provides annotations to mark tests and lifecycle methods; assertions with expected/actual output; test runners and test discovery; setup/teardown per test or per class; test grouping, filtering, and parameterized tests; reporting for IDEs and build tools; and extensions when customization is needed.

Authors focus on the behavior to verify instead of manually managing loops and reporting.

### 3.2. Unit Tests and JUnit's Role

JUnit is a framework for running tests; it does not decide on its own which test level a test belongs to. A JUnit test can be a unit test, an integration test, or another form of testing depending on its scope and the dependencies it uses.

`BookingTimeValidator` only handles two `Instant` values without needing network or database access. Tests for this class are unit tests because they verify a small unit in isolation.

### 3.3. JUnit Jupiter and JUnit Platform

In the JUnit 5 ecosystem:

- **JUnit Platform** provides the foundation for launching and discovering tests.
- **JUnit Jupiter** provides the programming model and API for JUnit 5 tests.
- **JUnit Vintage** supports running legacy JUnit 3/4 tests on the Platform when a project requires compatibility.

When writing new tests in this lesson, we use JUnit Jupiter. Do not confuse JUnit 4 annotations with JUnit Jupiter annotations, as the two APIs live in different packages.

## 4. Converting a Manual Check into JUnit

### 4.1. Directory Structure

A Maven project typically follows this layout:

~~~text
booking-validator/
  pom.xml
  src/
    main/
      java/
        com/example/booking/
          BookingTimeValidator.java
    test/
      java/
        com/example/booking/
          BookingTimeValidatorTest.java
~~~

Production code lives in `src/main/java`. Tests live in `src/test/java`. Build tools use this convention to compile and run tests separately.

### 4.2. Creating the First Test Class

Create `BookingTimeValidatorTest.java`:

~~~java
package com.example.booking;

import java.time.Instant;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BookingTimeValidatorTest {

    @Test
    void returnsTrueWhenEndIsAfterStart() {
        BookingTimeValidator validator = new BookingTimeValidator();
        Instant start = Instant.parse("2026-05-10T09:00:00Z");
        Instant end = Instant.parse("2026-05-10T10:00:00Z");

        boolean actual = validator.isValid(start, end);

        assertTrue(actual);
    }

    @Test
    void returnsFalseWhenEndEqualsStart() {
        BookingTimeValidator validator = new BookingTimeValidator();
        Instant start = Instant.parse("2026-05-10T09:00:00Z");

        boolean actual = validator.isValid(start, start);

        assertFalse(actual);
    }
}
~~~

JUnit detects methods annotated with `@Test` and runs them. If the assertion holds, the test passes. If it fails, JUnit records the test as failed and continues running the remaining tests according to the engine and configuration.

### 4.3. What Changed Compared to the Manual `main`?

There is no need to write a manual loop calling each scenario or catch `AssertionError` to count results; the test runner manages each test's status; each test has its own name and failure location; the build tool can automatically discover and run tests; and reports can be consumed in CI.

JUnit does not automatically make expected values right. The author must still choose a valid test basis, data, and meaningful assertions.

## 5. Arrange–Act–Assert Structure

### 5.1. Arrange — Set Up

Arrange sets up objects, data, and initial state:

~~~java
BookingTimeValidator validator = new BookingTimeValidator();
Instant start = Instant.parse("2026-05-10T09:00:00Z");
Instant end = Instant.parse("2026-05-10T10:00:00Z");
~~~

Data should be concrete, readable, and directly relevant to the scenario.

### 5.2. Act — Perform the Action

Act invokes the behavior under test:

~~~java
boolean actual = validator.isValid(start, end);
~~~

A test should usually have one primary action. If a test calls multiple independent operations, a failure makes it harder to tell which action caused the error.

### 5.3. Assert — Verify the Outcome

Assert compares `actual` with `expected`:

~~~java
assertTrue(actual, "A range ending later should be valid");
~~~

The message should explain the business meaning. Avoid messages that merely repeat variable names or say “failed”.

### 5.4. A Complete Test Using AAA

~~~java
@Test
void returnsFalseWhenEndIsBeforeStart() {
    // Arrange
    BookingTimeValidator validator = new BookingTimeValidator();
    Instant start = Instant.parse("2026-05-10T10:00:00Z");
    Instant end = Instant.parse("2026-05-10T09:00:00Z");

    // Act
    boolean actual = validator.isValid(start, end);

    // Assert
    assertFalse(actual, "An end before start must be rejected");
}
~~~

AAA is not mandatory JUnit syntax. It is a convention that makes tests easier to read and review. You can use Given–When–Then labels instead if the team agrees on them.

## 6. Choosing Appropriate Assertions

### 6.1. Boolean Assertions

~~~java
assertTrue(validator.isValid(start, end));
assertFalse(validator.isValid(start, start));
~~~

Use `assertTrue` or `assertFalse` when behavior is represented by a true/false condition.

### 6.2. Value Assertions

~~~java
assertEquals(60, actualDurationMinutes);
assertNotEquals("Pending", actualStatus);
~~~

`assertEquals` normally takes `expected` first and `actual` second. Keeping the right order makes failure output easy to interpret.

### 6.3. Null and Identity Assertions

~~~java
assertNotNull(bookingId);
assertNull(optionalValue);
assertSame(expectedInstance, actualInstance);
assertNotSame(firstInstance, secondInstance);
~~~

Use identity assertions only when the requirement specifically talks about the same object reference. For business data, value comparison is usually more appropriate.

### 6.4. Exception Assertions

If the contract requires an input to throw an exception, use `assertThrows`:

~~~java
IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> validator.parseRange("invalid")
);

assertEquals("Invalid range", error.getMessage());
~~~

This example assumes the class has a `parseRange` method. If the actual API returns `false` instead of throwing an exception, the test must assert `false`. Never force a particular error-handling style merely because an assertion is convenient.

`assertThrows` accepts exceptions of the specified type or any subtype. If an exact exception class match is required, consider the appropriate assertion API and verify the semantics of your JUnit version.

### 6.5. Grouping Related Assertions

~~~java
assertAll(
        "booking range",
        () -> assertTrue(validator.isValid(start, end)),
        () -> assertFalse(validator.isValid(end, start)),
        () -> assertFalse(validator.isValid(start, start))
);
~~~

`assertAll` runs all assertions in the group and reports all collected failures. Use it when checks collectively describe one related group of outcomes. Do not bundle too many unrelated behaviors together, as that makes failures harder to pinpoint.

### 6.6. Assertion Messages

~~~java
assertEquals(
        "Confirmed",
        actualStatus,
        "A valid booking should be confirmed"
);
~~~

Messages should help readers understand the claim. Do not include secrets or personal data in messages because reports may be archived or shared.

### 6.7. Do Not Confuse Java `assert` with JUnit Assertions

Java has an `assert` keyword, but checking with it depends on the JVM assertion flag, typically `-ea`. If disabled, the assertion expression may not execute at all.

JUnit assertions like `assertEquals` and `assertTrue` are JUnit API calls and always execute when the test runs. In a JUnit project, use the framework's assertion API for consistent reporting.

## 7. Setup and Teardown in the Test Lifecycle

### 7.1. Why Lifecycle Hooks Matter

A test may need to initialize objects or fixtures, prepare test data, open connections or resources, pin a clock or random seed, clean up data afterward, and close files/sockets/clients. Without organized setup and cleanup, tests easily depend on leftover state from earlier runs.

### 7.2. `@BeforeEach` and `@AfterEach`

Example:

~~~java
package com.example.booking;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class BookingTimeValidatorTest {

    private BookingTimeValidator validator;

    @BeforeEach
    void setUp() {
        validator = new BookingTimeValidator();
    }

    @AfterEach
    void tearDown() {
        validator = null;
    }

    @Test
    void acceptsAnIncreasingRange() {
        var start = java.time.Instant.parse("2026-05-10T09:00:00Z");
        var end = java.time.Instant.parse("2026-05-10T10:00:00Z");

        boolean actual = validator.isValid(start, end);

        assertTrue(actual);
    }
}
~~~

`@BeforeEach` runs before each test method. `@AfterEach` runs after each test method under the normal lifecycle, even when an assertion fails.

The example above merely illustrates the lifecycle for a lightweight object. There is no need to write teardown just to set a field to `null` when that adds no practical value. For files, databases, containers, or clients, teardown must release resources properly.

### 7.3. `@BeforeAll` and `@AfterAll`

`@BeforeAll` runs once before all tests in the class; `@AfterAll` runs last. With the default `PER_METHOD` lifecycle, these methods typically must be `static`. You can use `@TestInstance(TestInstance.Lifecycle.PER_CLASS)` to use instance methods, provided you understand instance and state sharing across tests.

Do not place shared mutable state in `@BeforeAll` if tests can modify it and affect each other.

### 7.4. Cleaning Up Resources Even When Tests Fail

If a test opens a resource, use a construct that guarantees closure:

~~~java
try (var stream = java.nio.file.Files.newInputStream(path)) {
    // Read test data.
}
~~~

For test-managed resources, teardown should be idempotent: calling it multiple times must not corrupt state. Clean up data by the test/run ID rather than deleting via broad conditions that could affect other tests.

### 7.5. `@TempDir`

JUnit Jupiter supports temporary directories for tests:

~~~java
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportFileTest {

    @TempDir
    Path tempDir;

    @Test
    void writesOutputIntoTemporaryDirectory() {
        Path output = tempDir.resolve("result.txt");
        // Call the exporter and assert the file content.
    }
}
~~~

JUnit manages the temporary directory lifecycle. This is a better choice when tests need temporary files instead of writing to a shared directory inside the repository.

## 8. Test Discovery — How Does JUnit Find Tests?

### 8.1. Tests Must Reside in the Test Source Set

In Maven, default test sources reside in `src/test/java`. With the Gradle Java plugin, default test sources also reside in `src/test/java`.

A file placed in `src/main/java` by mistake may be compiled as production code and will not be run as a test under default settings.

### 8.2. Annotations and Engines

JUnit Jupiter identifies test methods via `@Test` and related annotations. JUnit Jupiter dependencies must be on the test classpath to compile and run tests.

If only the API is present without the engine or proper Platform configuration, the IDE or build tool may fail to execute tests as expected.

### 8.3. Class Names and Maven Discovery Rules

Maven Surefire uses common default include conventions such as:

- `Test*.java`
- `*Test.java`
- `*Tests.java`
- `*TestCase.java`

Thus, `BookingTimeValidatorTest.java` matches. If you use a different naming pattern, inspect the plugin's include/exclude configuration.

The right class name alone is not enough: tests still require annotations, an engine, and matching build configuration.

### 8.4. Visibility in JUnit Jupiter

JUnit Jupiter allows test classes and test methods to have package-private visibility. You do not need to declare every class or method `public` as in some older JUnit guides.

However, constructors, nested tests, parameterized tests, and extensions each have specific rules; when a test is not discovered, check the documentation for your version and the discovery report.

### 8.5. Skipped or Undiscovered Tests

Common causes include:

- The file is in the wrong source directory.
- The class name does not match include patterns.
- Missing `@Test` or wrong import.
- Using JUnit 4 annotations when only Jupiter is configured.
- Missing JUnit engine.
- The test is disabled or a condition is not met.
- A build profile excludes tests from execution.
- The IDE uses a different classpath than the build tool.

Always inspect the number of discovered tests and skipped tests. A green build that ran zero tests proves nothing about quality.

## 9. Reading Failure Output

### 9.1. Assertion Failures

Suppose a test expects a range ending after `start` to be valid, yet `actual` returns `false`. JUnit might report:

~~~text
org.opentest4j.AssertionFailedError:
A range ending later should be valid ==> expected: <true> but was: <false>
    at com.example.booking.BookingTimeValidatorTest
       .returnsTrueWhenEndIsAfterStart(BookingTimeValidatorTest.java:24)
~~~

Read the test method name, expected value, actual value, message, and source line causing the failure. This is evidence that the assertion failed to match the expectation. Next, inspect the test basis, input, implementation, and actual value.

### 9.2. Errors During Execution

A test can error due to an unhandled exception, such as a `NullPointerException` during setup or a method call. This differs from an assertion failure: the test did not finish running its intended checks.

Read the stack trace from the throw site and trace back to the relevant line of code. Never alter assertions to mask an unexpected exception.

### 9.3. A Failure Is Not Always a Product Defect

A test may fail because the expected value is wrong or outdated, test data is invalid, setup failed, the test uses the wrong timezone, a test dependency is unavailable, or the product violates the requirement.

Classify the cause using evidence. JUnit only reports test execution results; it does not determine defect ownership on its own.

### 9.4. Maven and Gradle Reports

Maven Surefire usually writes reports in `target/surefire-reports`. Gradle typically generates HTML reports in `build/reports/tests/test` and XML results per configuration.

When CI fails, preserve reports, logs, build IDs, and required test data. Do not capture only the summary line, because failure details live in the individual reports.

### 9.5. Reading Summary Counts

Example summary:

~~~text
Tests run: 5, Failures: 1, Errors: 0, Skipped: 0
~~~

- `Tests run`: number of tests executed.
- `Failures`: tests whose assertions failed.
- `Errors`: tests that encountered execution errors outside normal assertions.
- `Skipped`: tests skipped due to annotations or conditions.

Exact semantics may vary slightly across runners/report providers; read the underlying report when classifying results.

## 10. Naming Tests So Readers Understand Behavior

### 10.1. Test Names Should Describe Condition and Outcome

Names like `test1`, `checkBooking`, or `shouldWork` do not tell readers which rule the test protects.

Better names:

- `returnsTrueWhenEndIsAfterStart`
- `returnsFalseWhenStartEqualsEnd`
- `returnsFalseWhenStartIsNull`
- `rejectsRangeWhenEndIsBeforeStart`

Clear names let reviewers understand the test without reading its entire body.

### 10.2. Common Naming Conventions

You can choose one of these styles:

~~~text
methodName_condition_expectedResult
returnsFalseWhenEndEqualsStart
shouldRejectAnEmptyTimeRange
givenEqualEndpoints_whenValidated_thenReturnsFalse
~~~

Do not mix multiple styles in the same suite without reason. Consistency and searchability matter most.

### 10.3. `@DisplayName`

JUnit supports display names:

~~~java
@Test
@org.junit.jupiter.api.DisplayName(
        "Rejects a range when the end equals the start"
)
void returnsFalseWhenEndEqualsStart() {
    // Arrange, Act, Assert.
}
~~~

`@DisplayName` can be friendly for report readers, while the method name remains stable for code review and searching.

### 10.4. Avoid Names Tied to Implementation

Test names should describe behavior, not private methods or internal algorithms unless those are part of the contract. When refactoring an implementation while preserving behavior, test names should still remain accurate.

## 11. Making Tests Deterministic and Independent

### 11.1. What Is a Deterministic Test?

A deterministic test produces consistent results when inputs, test basis, build, and relevant conditions do not change. Deterministic does not mean a system never has intermittent bugs; it means the test itself provides an explainable, reproducible signal within controlled conditions.

### 11.2. Avoid Relying on the Current Wall Clock

Do not write tests based on the actual execution time unless necessary:

~~~java
Instant start = Instant.now();
Instant end = Instant.now().plusSeconds(3600);
~~~

Time can shift between runs, across midnight, or across timezones. For time logic, use fixed timestamps:

~~~java
Instant start = Instant.parse("2026-05-10T09:00:00Z");
Instant end = Instant.parse("2026-05-10T10:00:00Z");
~~~

If production code must read the current time, inject `java.time.Clock` so tests can supply `Clock.fixed`. Do not mock all of time when passing a concrete `Clock` suffices.

### 11.3. Controlling Randomness

If a test uses randomness, log the seed; use fixed seeds in regression tests; record the actual input upon failure; do not use random inputs that make expected outcomes indeterminable; and shrink failing cases if a property-based testing tool supports shrinking.

Random exploration is valuable, provided failures are reproducible.

### 11.4. Avoid Shared Mutable State

Independent tests must establish their own preconditions and avoid modifying another test's data. Avoid shared mutable static fields, shared output files, identical booking IDs, shared user accounts with mutated state, overly broad cleanup queries, and dependencies on prior tests.

Use unique IDs per run/test and clean up only those specific resources.

### 11.5. Do Not Use Fixed Sleeps to Wait on Systems

`Thread.sleep(1000)` does not guarantee a dependency has finished. It may be too short in CI and unnecessarily slow when the system responds quickly.

For asynchronous integration tests, poll for a bounded business condition with a contract-aligned timeout and capture the final state on timeout. Pure unit tests like the validator example need neither sleep nor polling.

### 11.6. Do Not Depend on Execution Order

Every test must be able to run independently. Try running a test alone, running its class, and running the full suite. If outcomes change with order, investigate setup/teardown, shared data, static state, and shared resources.

### 11.7. Isolate Dependencies at the Right Level

Unit tests may use fakes or stubs for dependencies to focus on logic. Integration tests must verify interactions with real dependencies or appropriate test environments. Document what was substituted so conclusions are not overgeneralized.

## 12. Scaling Tests with Parameterized Tests

### 12.1. When Multiple Inputs Check the Same Rule

Instead of copying nearly identical methods, JUnit supports `@ParameterizedTest` with data sources.

~~~java
import java.time.Instant;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertFalse;

class BookingTimeValidatorParameterizedTest {

    static Stream<org.junit.jupiter.params.provider.Arguments>
    invalidRanges() {
        Instant start = Instant.parse("2026-05-10T09:00:00Z");

        return Stream.of(
                org.junit.jupiter.params.provider.Arguments.of(
                        start, start
                ),
                org.junit.jupiter.params.provider.Arguments.of(
                        start,
                        Instant.parse("2026-05-10T08:00:00Z")
                ),
                org.junit.jupiter.params.provider.Arguments.of(
                        null,
                        Instant.parse("2026-05-10T10:00:00Z")
                )
        );
    }

    @ParameterizedTest
    @MethodSource("invalidRanges")
    void rejectsInvalidRanges(Instant start, Instant end) {
        BookingTimeValidator validator = new BookingTimeValidator();

        assertFalse(validator.isValid(start, end));
    }
}
~~~

Each argument set produces a separate invocation of the parameterized test. When one dataset fails, reports can identify the corresponding invocation or arguments.

### 12.2. When Should You Use Them?

Use parameterized tests when multiple inputs check the same rule, expected results can be expressed concisely, data does not obscure scenario intent, and each invocation shares equivalent setup/cleanup.

If individual cases have distinct objectives or workflows, separate test methods are usually clearer.

### 12.3. Additional Dependency

Parameterized tests belong to the JUnit Jupiter Params module. With Maven, add `junit-jupiter-params` or use the aggregate `junit-jupiter` dependency to include the required Jupiter APIs under an appropriate configuration. The aggregate dependency example is shown in the build section.

## 13. Configuring Maven to Run JUnit

### 13.1. Dependencies and Plugins

Minimal `pom.xml` example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>booking-validator</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Because the dependency has `test` scope, JUnit does not become a runtime dependency of the application. Surefire connects test execution in the Maven `test` phase with JUnit Platform.

### 13.2. Running the Full Test Suite

From the directory containing `pom.xml`:

~~~shell
mvn test
~~~

Maven runs the lifecycle phases preceding `test`, compiles main and test sources, and invokes the configured test runner.

### 13.3. Running a Single Test Class

~~~shell
mvn -Dtest=BookingTimeValidatorTest test
~~~

This is useful while developing a specific test class or investigating a particular failure.

### 13.4. Viewing Reports

After running, check:

~~~text
target/surefire-reports/
~~~

Read the text/XML reports to inspect executed tests, failures, errors, skipped tests, and stack traces. CI can archive these reports as artifacts for later team review.

### 13.5. When Maven Reports No Tests

Verify that files are in `src/test/java`; class names match include patterns; methods have `@Test` from the Jupiter package; JUnit dependencies are on the test classpath; the Surefire version supports JUnit Platform; no profile or plugin configuration excludes tests; and the build log reports the count of discovered tests.

Never treat a green build with zero tests as passing test evidence.

## 14. Configuring Gradle to Run JUnit

### 14.1. Kotlin DSL

Example `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}

tasks.test {
    useJUnitPlatform()
}
~~~

`useJUnitPlatform` tells the Gradle test task to execute via JUnit Platform. If this setting is missing in a JUnit 5 project, test discovery may not work as expected.

### 14.2. Running Tests

Linux/macOS:

~~~shell
./gradlew test
~~~

Windows:

~~~shell
.\gradlew.bat test
~~~

Running a single class:

~~~shell
./gradlew test --tests "com.example.booking.BookingTimeValidatorTest"
~~~

### 14.3. Gradle Reports

Gradle typically generates HTML reports under:

~~~text
build/reports/tests/test/
~~~

Open the report to view total tests, durations, failures, and stack traces. Exact paths may vary by task or project configuration.

### 14.4. Do Not Mix Maven and Gradle Configs Arbitrarily

A project should designate one build tool as its source of truth. If a repository uses Gradle, do not add a `pom.xml` just to run one small test. Follow the repository's existing conventions and use the committed wrapper to keep build versions consistent.

## 15. From Local Tests to CI

### 15.1. Running Tests Before Committing

Basic workflow:

1. Compile production code.
2. Compile test code.
3. Run relevant tests.
4. Run the required full suite.
5. Inspect reports and resolve failures.
6. Commit alongside related changes.

Running a single test class gives fast feedback; running the suite catches cross-cutting impacts and regressions.

### 15.2. CI Must Run the Right Test Suite

Pipelines should use pinned JDK and build tool versions; use the Maven/Gradle wrapper when provided by the repository; explicitly invoke test tasks; return a non-zero exit code when required tests fail; archive test reports and diagnostic artifacts; and display discovered, executed, skipped, and failed test counts.

### 15.3. Distinguish Build Success from Test Coverage

A green build is meaningful only if tests were actually discovered and executed. It does not prove every requirement was tested or that no defects remain.

Reports must record scope: which test classes ran, which build, which environment, and which assertions were executed.

### 15.4. Do Not Bypass Failures by Disabling Tests

If a test is flaky, investigate the root cause and manage quarantine under a policy with an owner and deadline. Do not delete assertions or disable tests just to turn the pipeline green without documenting the risk.

## 16. Common Pitfalls When Getting Started with JUnit

| Issue | Possible cause | How to check |
|---|---|---|
| Tests not discovered | Wrong source directory or class name | Check test discovery and include patterns |
| Annotations not recognized | Imported JUnit 4 instead of Jupiter | Check package imports |
| No tests found | Missing engine or Platform config | Check dependencies and runner |
| Test passes but checks nothing | Missing assertion | Identify the claim and expected value |
| Test depends on an earlier test | Shared mutable state | Run alone, invert order, inspect cleanup |
| Test alternates between pass and fail | Timing, data, concurrency, environment | Save evidence from every attempt |
| Test is unusually slow | Repeated setup or external dependency | Measure time per phase |
| Confusing assertion message | Unclear expected/actual or message | Write assertions aligned with behavior |
| Failure is hidden | Caught exception or retries dropping history | Inspect runner config and reports |
| Green build with zero tests | Discovery/filtering misconfiguration | Check executed test count |

### 16.1. Importing JUnit 4 by Mistake

JUnit Jupiter:

~~~java
import org.junit.jupiter.api.Test;
~~~

JUnit 4:

~~~java
import org.junit.Test;
~~~

The two annotations reside in different packages. If a project uses Jupiter but a class accidentally imports JUnit 4, the Jupiter engine may not discover the tests.

### 16.2. Missing Static Import for Assertions

You can qualify calls as `Assertions.assertEquals` or use a static import:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
~~~

If the IDE cannot resolve `assertEquals`, check dependencies and imports before changing test logic.

### 16.3. Catching Exceptions and Continuing

Avoid writing tests like:

~~~java
try {
    service.performAction();
} catch (Exception ignored) {
    // Test continues and may pass.
}
~~~

If an exception is expected, use `assertThrows`. If it is unexpected, let the test runner record an Error so failures are never masked.

## 17. Hands-On Exercise: Converting a Manual Check to JUnit

### 17.1. Requirements

You receive a class validating booking time ranges:

- `start` and `end` must not be `null`.
- `end` must be after `start`.
- Equal timestamps are invalid.
- `end` before `start` is invalid.

Tasks:

1. Write `BookingTimeValidator` with an `isValid` method.
2. Write a `ManualCheck` program with `main` that compares expected and actual values.
3. Compile and run the program using `javac`/`java`.
4. Create `BookingTimeValidatorTest` using JUnit Jupiter.
5. Write tests for valid range, equal endpoints, reversed range, `null` start, and `null` end.
6. Structure each test according to Arrange–Act–Assert.
7. Add setup/teardown if fixtures require management; explain when teardown is unnecessary.
8. Name tests to express conditions and outcomes.
9. Run the single test class and the full suite via Maven or Gradle.
10. Introduce an intentional failure by altering an expected value, read the report, and restore the right expected value.
11. Explain why a passing test does not prove the entire booking module is defect-free.
12. Check whether tests depend on the current clock, randomness, shared state, or execution order.

### 17.2. Suggested Test Skeleton

~~~java
@Test
void returnsFalseWhenEndEqualsStart() {
    // Arrange
    BookingTimeValidator validator = new BookingTimeValidator();
    Instant start = Instant.parse("2026-05-10T09:00:00Z");

    // Act
    boolean actual = validator.isValid(start, start);

    // Assert
    assertFalse(actual);
}
~~~

Create separate methods for distinct meaningful conditions. If multiple input sets test the same rule with identical structure, consider a parameterized test.

### 17.3. Self-Assessment Criteria

The exercise succeeds when the manual check runs and exits with a non-zero status on a wrong expected value; JUnit tests are discovered by the runner; every test has an assertion expressing a clear claim; failure reports identify the method along with expected and actual values; setup/teardown leave no shared state; tests use fixed times and reproducible data; build commands and reports are recorded; and no tests are unintentionally skipped.

## 18. Project Record Templates

### 18.1. Test Case Record

~~~text
Test ID:
Class / method:
Behavior / requirement:
Precondition:
Input:
Expected:
Actual:
Assertions:
Test data / fixture:
Environment:
Build / commit:
Result:
Evidence / report:
~~~

### 18.2. Test Review Checklist

- [ ] Test name describes behavior and condition.
- [ ] Test resides in the test source set.
- [ ] JUnit annotations/imports match the version.
- [ ] Arrange–Act–Assert sections are clearly distinguishable.
- [ ] Expected value is independent of actual.
- [ ] Assertion checks the intended claim.
- [ ] Setup establishes necessary preconditions.
- [ ] Teardown releases resources.
- [ ] No dependency on test order.
- [ ] No uncontrolled clock or randomness.
- [ ] No fixed sleeps masking timing issues.
- [ ] Test is discovered by the build tool.
- [ ] Failure reports contain sufficient detail.
- [ ] CI runs tests and archives reports.

### 18.3. Build Result Record

~~~text
Build tool and version:
JDK version:
Command:
Commit / build:
Environment:
Tests discovered:
Tests executed:
Passed:
Failed:
Errors:
Skipped:
Report location:
Failure IDs:
Known limitations:
~~~

## 19. Key Takeaways

A manual Java check is a solid starting point: specify inputs, expected values, and actual values, and fail when they disagree. As test counts grow, JUnit provides a unified way to declare tests, informative assertions, lifecycles, discovery, and reporting so the team can maintain the suite.

Keep these principles in mind:

1. **Start from behavior:** write a small example with clear expected values before picking a framework.
2. **Adopt JUnit deliberately:** use annotations, assertions, and runners instead of ad-hoc management code.
3. **Separate Arrange–Act–Assert:** keep preconditions, actions, and conclusions easy to review.
4. **Manage lifecycles:** set up needed data and tear down resources safely.
5. **Understand test discovery:** check classes, source directories, dependencies, engines, and build configuration.
6. **Read failure output:** distinguish assertion failures from execution errors.
7. **Keep tests deterministic:** control time, randomness, data, dependencies, and execution order.
8. **Run through the build tool:** record the command, discovered test count, report, and corresponding build.

JUnit automates execution and reporting, yet the quality of your conclusions still relies on the test basis, expected values, data, and assertions the team designs. **A small, independent test with a clear name and reproducible results is the right foundation for scaling into a trustworthy suite.**
