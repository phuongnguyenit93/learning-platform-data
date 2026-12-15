# Separating Short Experiments from Application Code Requiring Full Testing

JShell is an interactive tool in the JDK that lets you enter and run Java expressions, statements, or declarations directly inside a session. It is very useful for quickly testing a hypothesis about an API, data type, calculation, or how a value is processed. However, a snippet that runs correctly in JShell only proves that the experiment works in the current context. It does not prove that the complete application compiles properly, integrates properly with other components, or meets requirements when running in a real environment.

An effective practice is to use JShell for rapid exploration, then turn important behaviors into automated tests in the project. The two steps serve different purposes and complement one another.

## 1. Which Tasks Suit JShell?

JShell suits small questions that can be tested in an isolated session:

- What value does a Java expression return for specific data?
- Which method or overload does an API provide that fits?
- Does a type conversion, string operation, collection, or Stream produce the expected result?
- How is an edge case such as an empty string, zero value, or negative input handled?
- How can a compiled class be called from code currently being written?
- Is an algorithm idea sound before putting it into main source code?

For example, you can quickly test a discounted price calculation rule. The code below uses integers to represent the smallest currency unit; integer division rounds down:

~~~java
int discountedPrice(int price, int percent) {
    if (price < 0) {
        throw new IllegalArgumentException("price must be non-negative");
    }
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException("percent must be between 0 and 100");
    }
    return Math.toIntExact((long) price * (100 - percent) / 100);
}

System.out.println(discountedPrice(360, 10));
System.out.println(discountedPrice(0, 10));
System.out.println(discountedPrice(1, 100));

assert discountedPrice(360, 10) == 324;
assert discountedPrice(0, 10) == 0;
assert discountedPrice(1, 100) == 0;
System.out.println("quick checks passed");
~~~

Output:

~~~text
324
0
0
quick checks passed
~~~

JShell can run both method declarations and assert statements. This is a good way to quickly try a few representative values and confirm a hypothesis before writing formal tests.

The example above is not a complete specification for monetary business logic. Rounding rules, currency units, taxes, value bounds, and decimal handling must be defined according to real requirements. JShell helps test rules; the development team must still decide and document the application's exact rules.

## 2. Interactive Testing and Preserving Experiments

Start JShell with the command:

~~~shell
jshell
~~~

Then enter declarations and expressions directly. JShell maintains state in the session: declared variables, methods, and classes can be used in subsequent snippets. This is convenient for exploration, but it can also make results depend on the order of what was entered.

Useful commands in the current session:

| Command | Purpose |
|---|---|
| /vars | View active variables and their values. |
| /methods | View declared methods. |
| /types | View types such as classes and interfaces. |
| /imports | View active imports. |
| /list | View entered snippet source code along with IDs. |
| /history | View command and code input history. |
| /save -all explore.jsh | Save snippet code to a file for reuse. |
| /open explore.jsh | Load and run file contents in the current session. |
| /reset | Recreate the JShell context and clear session declarations. |
| /exit | Exit JShell. |

An experiment worth reusing should be saved as a .jsh file rather than living only in terminal history. You can rerun the file with:

~~~shell
jshell --feedback concise explore.jsh
~~~

When an unexpected result appears, open a new session or use /reset and rerun the experiment from the beginning. This helps catch cases where code relies on an old variable or declaration left over in the session.

## 3. Directly Testing Compiled Application Classes

JShell is not limited to standalone expressions. You can load compiled application classes onto the classpath to test how real APIs are called.

For a Maven project, after compiling the main code:

~~~shell
mvn compile
jshell --class-path target/classes
~~~

For a Gradle project:

~~~shell
./gradlew classes
jshell --class-path build/classes/java/main
~~~

In JShell, import a class from the application's package and try calling it:

~~~java
import com.example.pricing.DiscountCalculator;

DiscountCalculator calculator = new DiscountCalculator();
System.out.println(calculator.discountedPrice(360, 10));
~~~

Replace the package and class names with your project's actual structure. If the class depends on external libraries, JShell's classpath must also include the required libraries. Being able to load a compiled class makes API exploration convenient, but does not replace the project's build and test steps.

## 4. Why Does JShell Not Replace Application Testing?

A JShell session is typically a sequence of interactive operations. A user can accidentally rely on variables, imports, or state created earlier. A fresh session, another machine, or an automated run might not have that same state.

Furthermore, snippets do not verify the entire application structure. JShell does not automatically run the full build, test, packaging, resource loading, dependency injection initialization, database migration, or environment configuration process of a project. Even if a compiled class can be loaded, that does not verify that other modules collaborate properly.

The following cases must be tested within the project:

- Behavior of multiple classes collaborating and exchanging data.
- Database reads/writes, transactions, migrations, and rollbacks.
- HTTP calls, timeout handling, retries, network errors, and authentication.
- Reading configuration, environment variables, resource files, and permissions.
- Concurrency, synchronization, race conditions, and resource lifecycle management.
- Serialization, data compatibility, and cross-module communication.
- Business rules with multiple branches, edge cases, or impact on real data.

A successful run in JShell also does not guarantee that the project's source code compiles cleanly from scratch. To confirm that, you must run builds and tests using the project's build tool.

## 5. Turning Experiments into Repeatable Unit Tests

Once you find the desired behavior in JShell, put the stable rule into an application class and write unit tests. Example discounted price calculation class:

~~~java
package com.example.pricing;

public final class DiscountCalculator {
    public int discountedPrice(int price, int percent) {
        if (price < 0) {
            throw new IllegalArgumentException("price must be non-negative");
        }
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException("percent must be between 0 and 100");
        }
        return Math.toIntExact((long) price * (100 - percent) / 100);
    }
}
~~~

In a project configured with JUnit Jupiter, you can write corresponding tests:

~~~java
package com.example.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void appliesPercentageDiscount() {
        assertEquals(324, calculator.discountedPrice(360, 10));
    }

    @Test
    void handlesZeroPriceAndFullDiscount() {
        assertEquals(0, calculator.discountedPrice(0, 10));
        assertEquals(0, calculator.discountedPrice(1, 100));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.discountedPrice(-1, 10)
        );
    }

    @Test
    void rejectsPercentageOutsideRange() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.discountedPrice(100, -1)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.discountedPrice(100, 101)
        );
    }
}
~~~

Each test has a name describing the behavior, sets up clear data, and verifies the result with assertions. When a test fails, the runner points out which test did not pass so you can investigate and fix it. The test suite can be rerun on developer machines and in CI without entering commands manually.

Run tests with the project's build tool:

~~~shell
# Maven
./mvnw test

# Gradle
./gradlew test
~~~

On Windows you can use the corresponding wrapper files mvnw.cmd and gradlew.bat. The project must have the appropriate JUnit Jupiter dependency and test runner configuration; keep library versions consistent with the project's current dependency management.

## 6. Distinguishing Unit Tests, Integration Tests, and End-to-End Tests

Not every test needs to run through the entire application. Choose the smallest scope that still verifies the required behavior:

| Test Type | Scope | Example |
|---|---|---|
| Unit test | A single class or logic unit, with controlled dependencies. | Price calculation, input validation, value conversion. |
| Integration test | Multiple real components wired together. | Repository with a test database, HTTP client with a mock server, transactions. |
| End-to-end test | A business flow passing through the application's main components. | Creating an order, test checkout, and verifying final state. |

Unit tests should run fast with minimal environment dependencies. Integration tests verify boundaries between components. End-to-end tests verify critical user flows in a configuration close to how the application is deployed.

JShell is most useful in the exploration step. It can test-call a method or compiled class, but does not provide test fixtures, isolated databases, test lifecycles, or integrated test reporting.

## 7. Workflow Combining JShell and the Test Suite

1. **Ask a small question:** define the exact expression, API, or rule to test.
2. **Try in JShell:** enter representative data, boundary values, and an error case. Observe the result or exception.
3. **Make the experiment repeatable:** save important snippets as a .jsh file; rerun in a fresh session to eliminate reliance on old state.
4. **Finalize the behavior:** confirm business rules, data types, bounds, and error handling before putting code into main sources.
5. **Write unit tests:** turn important cases into tests with clear names and specific assertions.
6. **Add integration or end-to-end tests:** when behavior depends on databases, networks, configuration, multiple modules, or user flows.
7. **Run the build and test suite:** verify from a clean project state and let CI execute the same test suite.

If JShell uncovers a bug, create a minimal experiment reproducing the bug, then turn that case into a regression test. Once fixed, the regression test must continue to pass in subsequent builds.

## 8. Common Misconceptions

- **Mistaking a working snippet for a tested application.** A snippet only confirms the code executed in the current session.
- **Relying on old session state.** A variable or import may have been declared earlier; retry from a fresh session.
- **Testing only happy-path data.** Empty, boundary, invalid values, and dependency failures must also be checked.
- **Looking only at printed output.** In automated tests, assertions must verify expected results; log lines do not automatically fail a test when results are wrong.
- **Not adding discovered bugs to the test suite.** Without a regression test, a bug can reappear.
- **Skipping the project build and tests.** Calling a class from JShell does not verify packages, modules, resources, or remaining components.

JShell shortens the exploration loop and clarifies how a small piece of Java behaves. Unit tests, integration tests, and end-to-end tests turn verified behaviors into repeatable evidence for the application. Use JShell for quick discovery, then put important rules into the formal test suite before relying on them in the application.