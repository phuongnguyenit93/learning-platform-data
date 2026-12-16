# Running the Same Test from the IDE and Gradle

## 1. Goal and context

During Java development, developers frequently click the **Run Test** button right inside the IDE for fast feedback. When opening a pull request or running CI, that exact same test is executed by **Gradle**. If the two ways of running use different dependencies, JDKs, test engines, or configurations, a test can show “green” on a developer's machine yet fail—or not even run—in the pipeline.

This lesson belongs to the **Tools and Environment** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, where we practice test doubles and Mockito to isolate dependencies in Java unit tests. We will use **one single test method** to compare execution via the IDE and Gradle. The expected outcome is that both execute the same business behavior, use the same mocks, and reach the same pass/fail conclusion.

After completing this lesson, you will know how to:

- Organize **src/main/java** and **src/test/java** following standard Gradle Java project layout.
- Configure **JUnit Jupiter**, **Mockito**, and **JUnit Platform** in Gradle.
- Run a single test method from the IDE's run button and via the **Gradle --tests** command.
- Distinguish an actually executed test from a Gradle task marked **UP-TO-DATE** or **FROM-CACHE**.
- Compare results, XML/HTML reports, assertion errors, and reasons why IDE and Gradle runs diverge.
- Keep unit tests independent of databases, networks, and environment by stubbing and verifying only necessary interactions.

**Assumptions for the example:** Java 17 or higher, a Java project using Gradle, and an existing **Gradle Wrapper** (**gradlew/gradlew.bat** scripts plus the **gradle/wrapper** directory). The example uses **Groovy DSL** syntax in **build.gradle**. Dependency versions are pinned so learners have a concrete, repeatable configuration; they are not meant to represent the newest releases.

## 2. What does “the same test” mean?

In the example, the test identifier is:

**com.example.orders.OrderServiceTest.chargesAndNotifiesWithCalculatedTotal**

This is the fully qualified name comprising the package, test class, and test method. We will run this method through two paths:

~~~mermaid
flowchart TD
    A["OrderServiceTest.chargesAndNotifiesWithCalculatedTotal"]
    A --> B["IDE: Run icon next to the method"]
    A --> C["Gradle Wrapper: test --tests FQCN.method"]
    B --> D["JUnit Jupiter executes the test"]
    C --> E["Gradle test task uses JUnit Platform"]
    E --> D
    D --> F["Mockito provides mocks and stubbing"]
    F --> G["Assertions + verify decide pass/fail"]
~~~

An IDE can use its **own test runner** or **delegate test execution to Gradle**. Therefore, you should not assume that seeing a green icon in both interfaces proves they use the same JDK and classpath construction. The practical goal is confirming that the **exact intended test is selected, the right test engine runs, and all assertions and interactions execute**, then checking configuration differences if any exist.

## 3. Setting up the Gradle project

Minimal project structure:

~~~text
order-testing-demo/
├── build.gradle
├── settings.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/orders/
    │           └── OrderService.java
    └── test/
        └── java/
            └── com/example/orders/
                └── OrderServiceTest.java
~~~

This is the default layout of the Gradle Java plugin. Test files live under **src/test/java**. Both files use the **com.example.orders** Java package so the test can access package-private types in the example.

### 3.1. File settings.gradle

~~~groovy
rootProject.name = 'order-testing-demo'
~~~

### 3.2. File build.gradle

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Role of each section:

| Configuration | Effect |
| --- | --- |
| **id 'java'** | Provides the **main/test** source sets and the **test** task |
| **mavenCentral()** | Repository from which JUnit and Mockito libraries are downloaded |
| **java.toolchain** | Requests a Java compiler/runtime matching the configured version, within Gradle and environment capabilities |
| **testImplementation** | Libraries available during test compilation and execution |
| **junit-bom** | Synchronizes versions of JUnit modules managed by the BOM |
| **mockito-junit-jupiter** | Integrates Mockito with Jupiter via **MockitoExtension** and pulls required Mockito components |
| **testRuntimeOnly junit-platform-launcher** | Provides the launcher for test execution |
| **useJUnitPlatform()** | Instructs Gradle to run tests using JUnit Platform, including Jupiter |

**Note:** **testImplementation** is a test-scoped dependency; Mockito does not need to appear in production code. Use the project's **Gradle Wrapper** so team members and CI run the Gradle version specified by the project. Toolchain configuration requires a compatible JDK to be pre-installed or provisioned by Gradle according to project settings; declaring a version in build.gradle alone does not guarantee the JDK is installed on every machine.

If your project already uses **build.gradle.kts** (Kotlin DSL), translate the syntax to Kotlin DSL instead of copying Groovy DSL verbatim into that file. The lesson uses a single DSL style for clarity of comparison.

## 4. Writing a service with dependencies to isolate

Put the following into **src/main/java/com/example/orders/OrderService.java**:

~~~java
package com.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public final class OrderService {
    private final PriceCatalog catalog;
    private final PaymentGateway payments;
    private final ConfirmationSender confirmations;

    public OrderService(
            PriceCatalog catalog,
            PaymentGateway payments,
            ConfirmationSender confirmations) {
        this.catalog = Objects.requireNonNull(catalog);
        this.payments = Objects.requireNonNull(payments);
        this.confirmations = Objects.requireNonNull(confirmations);
    }

    public OrderReceipt place(OrderRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                catalog.unitPrice(request.sku()), "Unit price is required");

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        String paymentId = payments.charge(
                request.customerId(), total);

        confirmations.send(
                request.customerId(), paymentId, total);

        return new OrderReceipt(paymentId, total);
    }
}

record OrderRequest(String customerId, String sku, int quantity) {}

record OrderReceipt(String paymentId, BigDecimal total) {}

interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}

interface PaymentGateway {
    String charge(String customerId, BigDecimal amount);
}

interface ConfirmationSender {
    void send(String customerId, String paymentId, BigDecimal amount);
}
~~~

**OrderService** is the **system under test (SUT)**. Three interfaces represent external dependencies:

- **PriceCatalog** provides unit prices. The test controls prices via stubbing.
- **PaymentGateway** provides payment IDs. The test only checks the call and simulated response, without connecting to a bank.
- **ConfirmationSender** performs the side effect of sending a confirmation. The test verifies the send request without actually sending a notification.

This example focuses on test runners and dependency isolation; real applications must include inventory checks, non-deterministic payment handling, order persistence transactions, and proper recovery mechanisms. Do not use this illustrative service as a production payment flow.

## 5. Creating the JUnit 5 and Mockito test

Put the following into **src/test/java/com/example/orders/OrderServiceTest.java**:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock PriceCatalog catalog;
    @Mock PaymentGateway payments;
    @Mock ConfirmationSender confirmations;

    @Test
    void chargesAndNotifiesWithCalculatedTotal() {
        // Arrange: controlled response data.
        when(catalog.unitPrice("BOOK-1"))
                .thenReturn(new BigDecimal("12.50"));
        when(payments.charge(
                "CUS-9", new BigDecimal("25.00")))
                .thenReturn("TX-17");

        OrderService service = new OrderService(
                catalog, payments, confirmations);

        // Act: run the real logic of the class under test.
        OrderReceipt actual = service.place(
                new OrderRequest("CUS-9", "BOOK-1", 2));

        // Assert: check results and business interactions.
        assertEquals(
                new OrderReceipt("TX-17", new BigDecimal("25.00")),
                actual);

        verify(payments).charge(
                "CUS-9", new BigDecimal("25.00"));

        verify(confirmations).send(
                "CUS-9", "TX-17", new BigDecimal("25.00"));
    }
}
~~~

This is the **exact same test method** we will invoke from both the IDE and Gradle. The **@Test** annotation tells JUnit Jupiter that this is a test method. **@ExtendWith(MockitoExtension.class)** manages the **@Mock** fields and mock lifecycle for the test.

The test intentionally does three things:

1. **Stubbing**: PriceCatalog returns **12.50**, PaymentGateway returns **TX-17**. Deterministic responses remove dependence on network or real data.
2. **State/result assertion**: quantity **2** times unit price **12.50** must equal **25.00**, and the receipt contains transaction ID **TX-17**.
3. **Key interaction verification**: OrderService requests charging **25.00** for the right customer and requests sending confirmation with the right data.

**BigDecimal** is compared with **equals** in this example, so keep *scale* in mind. With this data, **12.50 × 2** yields **25.00**, matching the expected value's scale. In applications where numerical equality regardless of scale is required, consider **compareTo(...) == 0** and appropriate currency rounding rules.

Do **not** verify every call just to increase assertion counts. Verifying the charge total and confirmation payload reflects business rules; verifying unnecessary internal details can make tests fragile during refactoring.

## 6. Running a single test method from the IDE

Modern Java IDEs all offer ways to run JUnit tests directly. Below are typical steps in **IntelliJ IDEA**; menu names may vary by version.

1. Open the project root folder containing **build.gradle** as a Gradle project.
2. Wait for the IDE to sync the Gradle model and download JUnit/Mockito. Confirm the IDE recognizes **src/test/java** as a test source root.
3. Open **OrderServiceTest.java**.
4. Click the run icon next to the **chargesAndNotifiesWithCalculatedTotal()** method.
5. Select **Run 'chargesAndNotifiesWithCalculatedTotal()'**. Avoid selecting the whole class when comparing a single method.
6. Observe the **Run/Test Results** window: method name, passed/failed status, duration, and stack trace if any.

In **Eclipse** (with Gradle and JUnit 5 support) or **VS Code** (with an appropriate Java Test Runner extension), you can run the method from its **Run Test** menu. The key is confirming the runner recognized the **@Test** method and picked up the dependencies from the Gradle model.

### 6.1. IDE test runner vs. delegating to Gradle

In IntelliJ IDEA, Gradle settings typically offer an option similar to **Run tests using: IntelliJ IDEA** or **Gradle** under **Settings → Build, Execution, Deployment → Build Tools → Gradle**. Names and locations can differ across IDE versions.

| Execution mode | Who orchestrates execution? | When is it useful? |
| --- | --- | --- |
| **IDE test runner** | The IDE builds the classpath/test process from the imported project configuration | Fast run/debug cycle while writing code |
| **IDE delegated to Gradle** | The IDE invokes the Gradle task to run tests | Matches Gradle CLI and build behavior closely |
| **Gradle CLI** | Gradle Wrapper executes the **test** task | Local verification matching the CI pipeline |

Whichever runner you select, the test must still be discovered and executed by Jupiter. If results differ between the IDE runner and Gradle CLI, compare the JDK, dependencies, environment variables, working directory, JVM arguments, and how the IDE synced Gradle.

**Important note:** running the IDE in Gradle-delegated mode reduces execution differences, but does not automatically eliminate every environment configuration difference.

## 7. Running that exact method via Gradle Wrapper

Open a terminal at the **project root directory**, where **gradlew.bat** and **build.gradle** reside.

### 7.1. On Windows PowerShell

~~~powershell
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest.chargesAndNotifiesWithCalculatedTotal"
~~~

### 7.2. On macOS/Linux

~~~bash
./gradlew test --tests 'com.example.orders.OrderServiceTest.chargesAndNotifiesWithCalculatedTotal'
~~~

In both commands, **test** is the Gradle task; **--tests** selects a single method by fully qualified class name. The string after it must match the package, class name, and method name in code. Using the fully qualified name avoids accidentally matching a test with the same method name in another package.

To run **the entire test class**, omit the method name:

~~~powershell
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest"
~~~

To run **all unit tests in the default source set**:

~~~powershell
.\gradlew.bat test
~~~

A successful result may look like:

~~~text
> Task :compileJava
> Task :compileTestJava
> Task :test

BUILD SUCCESSFUL
~~~

This is only an **illustrative output format**. Exact lines, cache notes, task counts, and timings depend on the project, Gradle version, and what needed compilation. When a test fails, the **:test** task usually fails, the build exits with a non-zero code, and a path to the test report is displayed.

### 7.3. Verifying the test actually executed

Gradle tracks task inputs and outputs. If nothing changed, the **test** task may show **UP-TO-DATE** or **FROM-CACHE**. In that case, a previous result was reused; you cannot look at **BUILD SUCCESSFUL** alone and claim the test method just executed in the current run.

To force Gradle to re-execute during comparison, run:

~~~powershell
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest.chargesAndNotifiesWithCalculatedTotal" --rerun-tasks
~~~

**--rerun-tasks** forces tasks in the command to run again even if inputs did not change. You do not need this flag for everyday runs; it is appropriate when verifying whether a method actually ran or was skipped by caching.

To see more execution detail, add **--info**; when diagnosing build script or plugin failures, use **--stacktrace**. These flags aid diagnosis but do not fix configuration issues by themselves.

## 8. Comparing results from both environments

After running from the IDE and Gradle, record the **test identifier, status, and evidence** instead of just comparing two green icons.

| Criterion | IDE | Gradle CLI | Expected conclusion |
| --- | --- | --- | --- |
| Class and method name | **OrderServiceTest.chargesAndNotifiesWithCalculatedTotal** | Same FQCN in **--tests** | Same test |
| Test engine | JUnit Jupiter | JUnit Platform running Jupiter | Same **@Test** semantics |
| Test double | MockitoExtension creates **@Mock** | MockitoExtension creates **@Mock** | Same stubbing and verify |
| Business assertions | Receipt **TX-17**, total **25.00** | Same expectations | Same pass result |
| Interactions | Charges exact amount, sends exact payload | Same verify | Same business contract |
| Execution environment | JDK/classpath built by IDE or Gradle | Gradle's JDK/classpath | Needs investigation if different |

A trustworthy result is not merely “IDE is green and Gradle is green,” but that the **same test truly executed** and all of its assertions ran.

### 8.1. Locating Gradle reports

In a typical Gradle Java project, the **test** task generates reports at:

~~~text
build/
├── reports/
│   └── tests/
│       └── test/
│           └── index.html
└── test-results/
    └── test/
        └── TEST-com.example.orders.OrderServiceTest.xml
~~~

The XML path above is the common default filename for a test class; project report settings or plugins may change paths and filenames.

The HTML report is helpful for viewing classes, test counts, failing tests, and stack traces. The XML report is useful for CI and automated test result aggregators.

### 8.2. If both execution paths produce different results

Keep the same source code and the same test filter, and check each item in order:

1. Has the IDE imported the latest **build.gradle**?
2. Is the IDE using its own runner or delegating to Gradle?
3. Do both runs use the same JDK, dependencies, and JUnit Platform?
4. Do environment variables, system properties, file paths, locale, timezone, or working directory alter the logic?
5. Does the test accidentally call a database, HTTP, system clock, or shared static state?
6. Did Gradle actually execute the test on this run, or was it **UP-TO-DATE/FROM-CACHE**?
7. Was the exact method selected, or did it run a whole class, another filter, or discover zero tests?

If the failure comes from an unstable real dependency, revisit isolation in the unit test. If it comes from execution configuration, fix the environment or build setup instead of adding arbitrary stubbing.

## 9. Testing a controlled failure

To confirm both runners catch assertion failures, perform a small exercise on the **same test method**:

1. Save the current test code or rely on IDE Undo so you can revert cleanly.
2. Temporarily change the expected paymentId in the receipt assertion from **"TX-17"** to **"TX-99"**, leaving stubbing and service code untouched.
3. Run the single test method in the IDE. Observe the assertion failure: expected **TX-99**, actual **TX-17**.
4. Re-run the same method via Gradle with **--rerun-tasks**. Observe the **test** task failing and locate the stack trace at the assertion line.
5. Restore the expected value to **"TX-17"** and re-run; both should pass.

Example of the temporary edit:

~~~java
assertEquals(
        new OrderReceipt("TX-99", new BigDecimal("25.00")),
        actual);
~~~

This is an **intentional test failure** to verify error reporting. Do not leave the wrong expected value in your final code. Also, since the test uses mocks, no real charge or email is triggered during the exercise.

An advanced exercise: temporarily change the total amount that OrderService passes to **PaymentGateway**. Depending on the change, stubbing may no longer match so the mock returns a default value; receipt assertions or interaction verification will detect the difference. This demonstrates that the test protects business behavior, not just test discovery.

## 10. Common errors when running from the IDE and Gradle

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| IDE shows no Run button next to the method | Test source root not recognized, missing JUnit import, or wrong **@Test** annotation | Check **src/test/java**, package, import **org.junit.jupiter.api.Test**, re-sync Gradle |
| Gradle reports no tests found for **--tests** | Wrong package/class/method name, bad filter, or tests not compiled | Match FQCN against the Java declaration; run the whole class to narrow down |
| Passes in IDE, Gradle misses JUnit 5 | Missing **useJUnitPlatform()** or appropriate JUnit dependencies | Check build.gradle and the Gradle test task |
| **MockitoExtension** not found | Missing **mockito-junit-jupiter** on the test classpath | Add the dependency and sync the project |
| **@Mock** is null | MockitoExtension not registered or mocks not initialized | Add **@ExtendWith(MockitoExtension.class)** properly |
| Gradle fails to compile records | Compiler JDK does not match the Java language level | Check Java toolchain and Gradle/JDK compatibility |
| Passes in IDE, fails in Gradle due to file paths | Test depends on the working directory | Load test fixtures/resources from the classpath rather than runner-dependent relative paths |
| Results vary by time or machine | Reading system clock, randomness, env vars, or global state | Inject **Clock**, ID generator, immutable config, or isolate dependencies |
| Gradle prints **UP-TO-DATE** | Inputs unchanged so previous task outputs were reused | Pass **--rerun-tasks** when proving tests just ran |
| **UnnecessaryStubbingException** | Mockito detected an unused stub during the test | Put stubbing only in the branch under test; avoid blanket lenient settings |
| Test passes without checking anything meaningful | Mock returns configured values while assertions are weak or matchers are too broad | Assert outcomes and verify business-meaningful arguments |

### 10.1. Ordered diagnostic practice

If the IDE passes while CLI fails, start with what is easiest to verify:

- **First**, verify the exact test name in the IDE and **--tests**. Comparing different tests is meaningless.
- **Next**, sync the Gradle project and check the runner/JDK. Use **--rerun-tasks** to confirm Gradle actually ran the test.
- **Then**, read the assertion stack trace or initialization error. Distinguish **test logic errors**, **missing dependency errors**, and **environment errors**.
- **Finally**, fix the root cause: fix the assertion if the expectation is wrong; fix the service if behavior is wrong; fix configuration if the test engine failed to start; replace a real dependency if the unit test hits I/O.

Avoid “fixing” a runner configuration error by removing verify calls or widening matchers to **any()**. That might turn the test green while hiding input data bugs.

## 11. Recommended workflow during development and code review

A consistent workflow for Java unit tests using Mockito:

1. Write or modify a business behavior in the SUT.
2. Run **the exact test method** from the IDE for fast feedback and debugging when needed.
3. Confirm the test isolates real dependencies, asserts outcomes, and verifies key business interactions.
4. Run that same method via **Gradle Wrapper --tests**; when ensuring fresh execution, add **--rerun-tasks**.
5. Before submitting changes, run the whole test class or the full **test** task depending on change scope.
6. Inspect Gradle reports if failures occur; fix the root cause rather than disabling tests.
7. Let CI execute through the Gradle Wrapper with controlled project settings. When a test fails on CI, use the test name and report to reproduce locally.

Key design takeaway of the mocking module: **the same unit test** is only trustworthy when dependencies are properly isolated. Mockito provides deterministic responses and verifies critical actions; JUnit Jupiter executes assertions; the IDE and Gradle are two ways of running that exact test. A test designed around the business contract has a much better chance of surviving internal implementation refactors.

## 12. Practice exercises and self-assessment

**Exercise 1 — Matching runs.** Create the project following the lesson structure, run **chargesAndNotifiesWithCalculatedTotal** from the IDE and Gradle CLI. Record the test name, status, and report path. Confirm it is the exact same method.

**Exercise 2 — Intentional red.** Change the expected paymentId to **TX-99**, re-run in both environments, and read the expected/actual message. Restore it and confirm both pass again.

**Exercise 3 — Scope selection.** Run one method with **--tests**, then the whole class, and finally the full **test** task. Observe how many tests execute and explain why the scopes differ.

**Exercise 4 — Cache check.** Run the exact same command twice and observe **UP-TO-DATE/FROM-CACHE** if it appears. Then add **--rerun-tasks** and explain the difference between “build succeeded” and “tests just re-ran.”

**Exercise 5 — Investigating divergence.** Suppose the IDE runs JUnit Jupiter successfully while Gradle reports zero tests found. Identify the first three details you would check and how to use them to pinpoint the error.

**Exercise 6 — Strengthening Mockito usage.** Replace the **ConfirmationSender** verification with an **ArgumentCaptor<BigDecimal>** to capture the actual total sent; compare this value against **25.00**. Explain when a captor is more useful than direct argument matching and why you should not inspect every internal call.

Extension snippet for Exercise 6 (replacing the confirmation send verification in the test method):

~~~java
org.mockito.ArgumentCaptor<BigDecimal> amountCaptor =
        org.mockito.ArgumentCaptor.forClass(BigDecimal.class);

verify(confirmations).send(
        org.mockito.ArgumentMatchers.eq("CUS-9"),
        org.mockito.ArgumentMatchers.eq("TX-17"),
        amountCaptor.capture());

assertEquals(
        0,
        amountCaptor.getValue().compareTo(new BigDecimal("25.00")));
~~~

Use **eq(...)** for the first two parameters because in a single Mockito call, arguments must use matchers consistently once **capture()** is used. **ArgumentCaptor** is most helpful when you need to inspect data the SUT constructs and passes out. In this simple test, **verify** with direct arguments remains clear and completely sufficient.

### End-of-lesson checklist

- [ ] Production files are in **src/main/java** and JUnit test files are in **src/test/java**.
- [ ] **build.gradle** declares JUnit Jupiter, Mockito, and **useJUnitPlatform()**.
- [ ] The IDE recognizes **@Test** and **@ExtendWith(MockitoExtension.class)**.
- [ ] Successfully ran **OrderServiceTest.chargesAndNotifiesWithCalculatedTotal** from the IDE.
- [ ] Ran the same method via **Gradle Wrapper test --tests**.
- [ ] Understand when Gradle reuses task outputs and how to use **--rerun-tasks**.
- [ ] Verified assertions and verify calls; tests do not hit real payment or email systems.
- [ ] Know where to find HTML/XML reports and investigate discrepancies between IDE, CLI, and CI.

Once these steps are complete, you have a reliable way to run and verify **the same Java unit test using Mockito** from your personal development environment to the build tool. Reliable reproducibility comes from both runner configuration and designing tests that isolate dependencies, stub intentionally, and verify interactions just enough.
