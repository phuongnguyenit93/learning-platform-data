# Verifying the Environment with a Minimal Standalone Test

## 1. Goal of the environment check

Before using **test doubles and Mockito** to isolate repositories, HTTP clients, or other dependencies in Java unit tests, you need to confirm that the testing toolchain actually works. A standalone test (*smoke test*) catches JDK, dependency, test runner, or Mockito configuration errors early.

In this lesson, we create a tiny Java project using **JUnit Jupiter (JUnit 5)**, **Mockito**, and **Maven**, and run exactly **one test**. The test will:

1. Be discovered and executed by JUnit 5.
2. Receive a mock initialized by `MockitoExtension`.
3. Use `when(...).thenReturn(...)` to stub a response from a dependency.
4. Call a real Java class and use `assertTrue(...)` to check the result.
5. Use `verify(...)` to confirm a meaningful interaction.

The expected outcome is **one test running and passing**. This confirms the toolchain can run a basic unit test without needing Spring Boot, a database, external networks, or main application source code.

> Note: Maven needs to download dependencies from the repository if the machine does not have them cached yet; once downloaded, **the test itself makes no network calls and accesses no external systems**.

## 2. Preparing the tools

The example uses Java 17 or higher with an installed JDK and Maven runnable from a terminal.

Check in your terminal:

~~~powershell
java -version
javac -version
mvn -version
~~~

The output should show `java` and `javac` at a compatible version (e.g., Java 17) and `mvn -version` reporting that Maven uses the right JDK. If `mvn -version` points to an older JDK than intended for compiling, update `JAVA_HOME` and `PATH` before continuing.

In real projects, adhere to the JDK, Maven/Gradle wrapper, and dependency versions managed by your project. The versions below are **a pinned sample set for reproducibility**, not an implication that these are the newest releases.

## 3. Creating a minimal Maven project independent of the main app

Create a new directory, such as `mockito-smoke-check`, with this structure:

~~~text
mockito-smoke-check/
├── pom.xml
└── src/
    └── test/
        └── java/
            └── demo/
                └── MockEnvironmentSmokeTest.java
~~~

There is no need to create `src/main/java` for this example: the simple class under test will be declared right inside the test file. Doing so proves JUnit and Mockito work on their own without interference from an existing application's setup.

Create `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>mockito-smoke-check</artifactId>
    <version>1.0.0</version>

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

        <dependency>
            <groupId>org.mockito</groupId>
            <artifactId>mockito-junit-jupiter</artifactId>
            <version>5.15.2</version>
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
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Components in the configuration:

| Component | Role in the smoke test |
| --- | --- |
| JDK and `maven-compiler-plugin` | Compiles Java test code; `release` sets the target language/API version. |
| `junit-jupiter` | Provides `@Test`, assertions, and the JUnit Jupiter test execution engine. |
| `mockito-junit-jupiter` | Provides `MockitoExtension` and the Mockito dependencies needed for `@Mock`. |
| `maven-surefire-plugin` | Discovers and runs tests during Maven's `test` phase. |
| `failIfNoTests=true` | Fails the test command if the runner finds no tests; prevents misreading a “green build that ran 0 tests.” |

Dependencies with `scope=test` are only needed for compiling and running tests. There is no need to add Spring, real repositories, or any database.

## 4. Writing a single self-contained test

Create `src/test/java/demo/MockEnvironmentSmokeTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class MockEnvironmentSmokeTest {

    interface StockPort {
        int available(String sku);
    }

    static final class ShippingDecision {
        private final StockPort stock;

        ShippingDecision(StockPort stock) {
            this.stock = stock;
        }

        boolean canShip(String sku, int requested) {
            return requested > 0 && stock.available(sku) >= requested;
        }
    }

    @Mock
    StockPort stock;

    @Test
    void junitAndMockitoWorkTogether() {
        // Arrange: simulate result from the stock checking port.
        when(stock.available("BOOK-01")).thenReturn(5);
        ShippingDecision decision = new ShippingDecision(stock);

        // Act: run the real logic of the unit under test.
        boolean allowed = decision.canShip("BOOK-01", 3);

        // Assert: JUnit verifies the outcome, Mockito confirms interaction.
        assertTrue(allowed, "Sufficient stock should allow shipping");
        verify(stock).available("BOOK-01");
    }
}
~~~

This is an **independent, minimal** test:

- `ShippingDecision` is the **real object under test** (*system under test*), comparing available stock against requested quantity.
- `StockPort` represents the dependency, without a database, API, or real implementation.
- `@ExtendWith(MockitoExtension.class)` enables Mockito's JUnit Jupiter integration and initializes the `@Mock StockPort stock` field before each test.
- `when(stock.available("BOOK-01")).thenReturn(5)` configures **stubbing**. The test explicitly decides the warehouse “has 5 units.”
- `assertTrue(allowed)` verifies `ShippingDecision`'s behavior when ordering 3 units.
- `verify(stock).available("BOOK-01")` confirms the class under test queried the exact SKU. If the class did not call the port as expected, Mockito fails the test.

The example uses a mock in a **stub** role (supplying responses) while also applying **verification** to check interaction. It is sufficient to confirm basic Mockito syntax and configuration; `ArgumentCaptor`, spies, fakes, or multiple matchers are not needed yet. Bring those techniques into business tests when there is a specific reason.

## 5. Running the test and reading the output

Open a terminal in the folder containing `pom.xml` and run:

~~~powershell
mvn -Dtest=MockEnvironmentSmokeTest test
~~~

After Maven finishes downloading dependencies and executing, a successful result will contain output **similar to**:

~~~text
Running demo.MockEnvironmentSmokeTest
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

Exact wording, timings, and log lines may vary across JDKs, Maven versions, and operating systems. Two things must be confirmed:

1. **`Tests run: 1`:** the test was discovered and actually executed, not merely compiled.
2. **`Failures: 0, Errors: 0`:** JUnit assertions and Mockito stubbing/verification all completed without error.

Running `mvn test` instead of specifying `-Dtest` runs every matching test in the project; therefore the example uses `-Dtest` to isolate a single smoke test.

### Verifying the test runner actually reports failures

To make sure the runner is not ignoring assertions, **temporarily** change `assertTrue(allowed, ...)` to `assertFalse(allowed, ...)` (and import `assertFalse` from JUnit), then re-run the command. Since `allowed` is `true`, the test must fail and Maven must report `BUILD FAILURE`. Afterward, **restore the original assertion** and confirm the test passes again. This step is optional, yet helpful when setting up a test project for the first time.

## 6. If the project uses Gradle instead of Maven

You do not need both configurations for a smoke test. For a Gradle project using Groovy DSL, the corresponding test setup can be declared as:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Place the same Java file at `src/test/java/demo/MockEnvironmentSmokeTest.java`. Using Gradle Wrapper on Windows, run:

~~~powershell
.\gradlew.bat test --tests demo.MockEnvironmentSmokeTest
~~~

On Linux/macOS shells, the corresponding command is `./gradlew test --tests demo.MockEnvironmentSmokeTest`. Use the project's managed configuration and versions if already declared; do not add duplicate dependencies just to mirror the example.

## 7. Troubleshooting common environment errors

| Symptom | Common cause | How to check and fix |
| --- | --- | --- |
| `java`, `javac`, or `mvn` not recognized | JDK/Maven not installed or `PATH` incorrect | Run version checks, configure `JAVA_HOME` and `PATH`, and reopen the terminal. |
| `release version 17 not supported` | Maven is running on a JDK lower than 17 | Check `mvn -version`; select the right JDK and re-run. |
| `package org.junit.jupiter.api does not exist` | JUnit dependency not downloaded or misdeclared | Check `pom.xml`, `scope=test`, and download errors in the logs. |
| `package org.mockito... does not exist` | Missing `mockito-junit-jupiter` or failed dependency download | Check artifact name, test dependencies, and Maven repository connectivity. |
| `No tests were executed` or `Tests run: 0` | Wrong name, file location, `@Test` annotation, or runner configuration | Check package `demo`, `MockEnvironmentSmokeTest.java`, class/method, and Surefire. |
| Mock initialization error or `MockitoException` | Mockito/Byte Buddy incompatible with current runtime or JVM blocked instrumentation | Read the root cause in the stack trace; check JDK, Mockito version, and agent guidance for the active version. |
| `AssertionFailedError` | Stub argument mismatch, wrong business outcome, or assertion was intentionally flipped | Check the SKU string, stubbed value, and `5 >= 3` calculation. |
| `Wanted but not invoked` | Real class did not call the mock as `verify(...)` expected | Check that the mock was passed to the object, conditional branches, and actual arguments. |

Some JDK versions may print a **warning** regarding Mockito dynamically loading a Java agent. If the test still passes, the warning does not automatically mean the environment is broken. If the JVM genuinely refuses instrumentation, configure the Java agent according to Mockito's guidelines and your JVM policy; do not disable safeguards indiscriminately.

## 8. What does this smoke test confirm, and what does it not confirm?

| Confirmed when the test passes | Not yet confirmed |
| --- | --- |
| The Java compiler can compile test code. | Actual application source code and configuration are correct. |
| JUnit Jupiter discovers, runs, and evaluates assertions. | Spring context, dependency injection, and production wiring work properly. |
| Mockito creates mocks via its extension. | Repositories, databases, and transactions work properly. |
| `when(...).thenReturn(...)` returns stubbed data. | External APIs, network, timeouts, and serialization work properly. |
| `verify(...)` detects the specified interaction. | Mocks accurately reflect the contracts of every dependency in the real system. |

This is a **unit test environment** check, not an integration test. In subsequent business tests, use mocks/stubs/fakes to isolate only the needed dependencies, use matchers or `ArgumentCaptor` when input arguments must be inspected, and verify only meaningful interactions. Connections to real databases, HTTP servers, or brokers must be validated by integration-level tests.

**Practice completion criteria:** you have a self-contained test file, the run command executes exactly one test, the output shows `Tests run: 1, Failures: 0, Errors: 0`, and you can explain the roles of JUnit assertions, stubbing, and `verify` in the example. Once these conditions are met, the environment is ready to move on to Mockito lessons with richer business scenarios.
