# JUnit, Assertions, and Fixture Lifecycle

An automated test is valuable when it **catches incorrect behavior**, accurately describes the program's contract, and produces repeatable results. Merely calling a method without any checks proves nothing about correctness. Conversely, a test suite that depends on the real clock, shared mutable data, or execution order can fail randomly even when business logic has not changed.

In the Java ecosystem, **JUnit** is the standard foundation for writing and running tests. This lesson focuses on three closely connected components:

1. **JUnit Jupiter:** the annotations and APIs used to describe tests, organize execution, and integrate with build tools.
2. **Assertions:** checks verifying whether *actual results* match *expectations*, including exceptions, execution duration, and object state.
3. **Test fixture lifecycle:** how data and resources are prepared, isolated, and cleaned up before and after each test or group of tests.

This lesson belongs to the **Testing and Quality** chapter of the **JAVA_VERSION_JAVA27 – Java 27 and Related Knowledge** module. The content uses **JUnit Jupiter 6.1.3**, a current stable release compatible with JDK 27 (JUnit 6 requires Java 17 or later), alongside Java SE 27 APIs. JUnit is an **external library outside the JDK**: it does not appear simply because a project is configured for Java 27. Following the requirement to use relevant modern practices, new examples do not rely on JUnit 4 mechanisms such as `@RunWith`, `@Before`, `@After`, or JUnit Vintage.

## 1. How Do JUnit Platform, Jupiter, and Vintage Differ?

Modern JUnit has three commonly seen components:

| Component | Role | Use in New Java 27 Projects? |
| --- | --- | --- |
| **JUnit Platform** | Discovers, coordinates, and launches test engines; integrates with IDEs, Maven, and Gradle | **Yes** |
| **JUnit Jupiter** | Test-writing API (`@Test`, `@BeforeEach`, `Assertions`, etc.) and the Jupiter test engine | **Yes** |
| **JUnit Vintage** | Compatibility engine for running JUnit 3/4 tests during migration | **Do not use for new test foundations**; consider only temporarily during migration |

Execution flow:

```text
    src/test/java (Jupiter tests)
              |
              v
      Maven / Gradle / IDE
              |
              v
         JUnit Platform
              |
              v
       Jupiter TestEngine
              |
        +-----+-------+
        |             |
       Test A        Test B
        |             |
    assertions    assertions
        |             |
        +------+------+
               |
       Test results / reports
```

Imports in test code typically come from `org.junit.jupiter.api`, not `org.junit.Test` or `org.junit.Assert` from JUnit 4.

**Distinction to keep in mind:** JUnit 6.1.3 requires **Java 17+ to run JUnit itself**, but that does not force application code to target Java 17 language features. For a Java 27 module, choose a JDK/toolchain that supports `--release 27` and configure the build accordingly.

## 2. Installing Dependencies and Running Tests with Gradle or Maven

For `@Test` code to be recognized by IDEs and build tools, a compatible **JUnit Jupiter API and test engine** must be on the test classpath/module path.

### 2.1. Gradle Kotlin DSL (`build.gradle.kts`)

Example using the JUnit BOM to align artifact versions:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:6.1.3"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

`useJUnitPlatform()` tells Gradle to run tests on the JUnit Platform. The BOM keeps JUnit dependencies compatible. `junit-jupiter` is the aggregator artifact pulling in the API, engine, and required support per JUnit dependency metadata; `junit-platform-launcher` supports reliable launching from build tools and IDEs.

Run:

```shell
./gradlew test
```

On Windows, use the appropriate wrapper: `gradlew.bat test`. This is a **command for learners**, not output executed while authoring this documentation.

### 2.2. Maven (`pom.xml`)

Example declaring the BOM, JUnit Jupiter, and Maven Surefire for testing Java 27:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.testing</groupId>
    <artifactId>junit-fixture-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>27</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit</groupId>
                <artifactId>junit-bom</artifactId>
                <version>6.1.3</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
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
        </plugins>
    </build>
</project>
```

`Surefire` 3.0.0 and above supports JUnit 6 under current requirements; version 3.5.4 here is an **example configuration**, not a claim of being the latest Maven plugin release. In Gradle/Maven or frameworks with their own dependency management, use compatible versions approved by your project team. You do not declare both build systems in the same project.

Run:

```shell
mvn test
```

### 2.3. Standard Source Layout

```text
src/
  main/
    java/
      example/pricing/InvoiceCalculator.java
  test/
    java/
      example/pricing/InvoiceCalculatorTest.java
    resources/
      ... dedicated test data ...
```

Application code lives in `src/main/java` and test code in `src/test/java`; `@Test` code normally does not belong in production artifacts. When running tests in an IDE, make sure the IDE uses the same JDK and dependency resolution as the build tool.

## 3. A Minimal Test and the Arrange–Act–Assert Pattern

`@Test` marks a method as a test case in JUnit Jupiter:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ArithmeticTest {
    @Test
    void addingTwoNumbersProducesTheirSum() {
        // Arrange: prepare inputs.
        int first = 2;
        int second = 3;

        // Act: invoke the code under test.
        int actual = Math.addExact(first, second);

        // Assert: verify the observable result.
        assertEquals(5, actual);
    }
}
```

The three common steps are **AAA**:

1. **Arrange:** set up the fixture and inputs, and prepare required dependencies.
2. **Act:** trigger one business behavior.
3. **Assert:** verify the required result, error, or side effect.

Not every test needs three AAA comments, but thinking in terms of separating the three steps clarifies **what** the test is verifying. Method names should describe behavior, e.g., `rejectsNegativeQuantity` rather than `test1`.

### 3.1. Assertions Must Verify a Concrete Contract

Poor example:

```java
@Test
void badExample() {
    calculator.total(price, quantity, shipping);
    // No assertion, no verification of behavior or outcome.
}
```

The test above only catches certain unexpected exceptions. If the contract requires an exact monetary total, verify the **value**; or if you only intend to assert that no exception is thrown, use `assertDoesNotThrow(...)` and name the test accordingly.

### 3.2. Assertion Failures Help Pinpoint Regressions

`assertEquals(expected, actual)` fails when the two values are not equal under the assertion's comparison rules. The standard convention is **expected first, actual second**; JUnit reports expected/actual values clearly for reading CI reports.

## 4. Common Assertions in JUnit Jupiter

Assertion methods are centered in `org.junit.jupiter.api.Assertions`:

| Assertion | Used to Verify | Short Example |
| --- | --- | --- |
| `assertEquals(expected, actual)` | Values are equal | `assertEquals(42, result)` |
| `assertNotEquals(a, b)` | Values differ | `assertNotEquals("", name)` |
| `assertTrue(condition)` | Condition is true | `assertTrue(total.signum() >= 0)` |
| `assertFalse(condition)` | Condition is false | `assertFalse(items.isEmpty())` |
| `assertNull(value)` | Value is `null` | `assertNull(missing)` |
| `assertNotNull(value)` | Value is non-`null` | `assertNotNull(customer)` |
| `assertSame(expected, actual)` | Same **object identity** | `assertSame(singleton, resolved)` |
| `assertNotSame(a, b)` | Different **object identity** | `assertNotSame(first, second)` |
| `assertArrayEquals(expected, actual)` | Array contents are equal | `assertArrayEquals(new int[]{1}, values)` |
| `assertIterableEquals(expected, actual)` | Elements in matching order | `assertIterableEquals(List.of(1, 2), result)` |
| `assertInstanceOf(Type.class, value)` | Instance of expected type | `assertInstanceOf(Number.class, value)` |
| `assertThrows(Type.class, code)` | Throws exception of expected type or subtype | `assertThrows(IllegalArgumentException.class, action)` |
| `assertThrowsExactly(Type.class, code)` | Throws **exact** exception type | `assertThrowsExactly(IllegalStateException.class, action)` |
| `assertDoesNotThrow(code)` | Throws no exception | `assertDoesNotThrow(service::refresh)` |
| `assertAll(heading, executables...)` | Groups multiple assertions | `assertAll("invoice", ...)` |
| `assertTimeout(duration, executable)` | Execution time does not exceed target | `assertTimeout(Duration.ofSeconds(2), action)` |

The expressions in the last column are **snippets**; variables/methods like `result` or `action` must be declared in real tests.

### 4.1. Value Equality vs. Object Identity

`assertEquals` checks **value** equality according to the data type; `assertSame` checks whether two references point to the **same object**.

```java
String first = new String("hello");
String second = new String("hello");

assertEquals(first, second);     // PASS: contents are equal.
assertNotSame(first, second);    // PASS: two distinct objects.
```

Do not use `assertSame` to check whether two `record`/DTO instances hold equal data unless business rules require sharing the same instance.

### 4.2. Comparing `BigDecimal` and Floating-Point Numbers

`BigDecimal.equals` compares both **value and scale**. Therefore:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

assertNotEquals(a, b);                    // Different scale.
assertEquals(0, a.compareTo(b));          // Numerically equal.
```

For money, the check depends on the **scale contract**: if the API promises always two decimal places, `assertEquals` with `"10.00"` makes sense; if only numeric value matters, use `compareTo`.

For approximate `double`/`float` calculations, consider the overload with **delta/tolerance**:

```java
assertEquals(0.3, 0.1 + 0.2, 1e-9);
```

Do not force every floating-point computation into exact equality when rounding is inherent to the algorithm.

## 5. Testing Exceptions with `assertThrows` and `assertThrowsExactly`

Testing failure paths is a vital part of the contract:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ValidationTest {
    @Test
    void rejectsNegativeQuantity() {
        IllegalArgumentException ex = assertThrows(
                IllegalArgumentException.class,
                () -> validateQuantity(-1));

        assertEquals("quantity must be non-negative", ex.getMessage());
    }

    private static void validateQuantity(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException(
                    "quantity must be non-negative");
        }
    }
}
```

`assertThrows(IllegalArgumentException.class, ...)` accepts `IllegalArgumentException` **or any subclass** of it. If the contract requires the **exact** exception type:

```java
IllegalArgumentException ex = assertThrowsExactly(
        IllegalArgumentException.class,
        () -> validateQuantity(-1));
```

In JUnit 6/Jupiter, both methods **return the caught exception object** so you can inspect its `message`, `cause`, or domain properties.

### 5.1. Do Not Confuse the Failure Message with the Exception Message

```java
assertThrows(
        IllegalArgumentException.class,
        () -> validateQuantity(-1),
        "Expected a validation failure");
```

The trailing string is the **message displayed if the assertion fails**, not the required text of the thrown exception. To verify `exception.getMessage()`, use a separate assertion.

### 5.2. Put Only the Operation Expected to Throw Inside the Lambda

Avoid:

```java
assertThrows(IllegalArgumentException.class, () -> {
    prepareExternalData();  // Could throw the same exception type.
    validateQuantity(-1);  // The operation actually under test.
});
```

If setup can also throw `IllegalArgumentException`, the test may **pass because of an error in the wrong place**. Keep setup outside and the lambda short:

```java
prepareExternalData();
assertThrowsExactly(
        IllegalArgumentException.class,
        () -> validateQuantity(-1));
```

`prepareExternalData` is an illustrative method. In good unit tests, setup usually does not need external I/O when a fake/stub can replace it.

## 6. Grouped Assertions, Lazy Messages, and Returned Values

### 6.1. `assertAll` to Report Multiple Failures in One Run

```java
record Customer(String name, int age, boolean verified) {}

Customer customer = new Customer("An", 25, true);

assertAll("customer",
        () -> assertEquals("An", customer.name()),
        () -> assertTrue(customer.age() >= 18),
        () -> assertTrue(customer.verified()));
```

JUnit attempts all assertions in the group and aggregates typical failures into a `MultipleFailuresError`. This is useful when verifying **a single result object with multiple related fields**. Do not lump unrelated business conditions together just to reduce test-case count.

### 6.2. Failure Messages via Supplier

```java
assertEquals(
        3,
        results.size(),
        () -> "Unexpected result count: " + expensiveToFormat(results));
```

`Supplier<String>` lets you **build the message only when needed**, avoiding expensive string formatting on the passing path. `expensiveToFormat` and `results` are hypothetical placeholders.

### 6.3. `assertDoesNotThrow` Does Not Replace Result Verification

```java
String normalized = assertDoesNotThrow(
        () -> "  java  ".strip());

assertEquals("java", normalized);
```

When a business operation has a meaningful return value, assert on it rather than merely checking that it "does not throw."

## 7. Java `assert` and JUnit Assertions Are Different Mechanisms

Java has the language keyword `assert`:

```java
assert count >= 0 : "count must not be negative";
```

Java language assertions are normally **disabled** unless the JVM is started with `-ea`/`-enableassertions`. Therefore, a test relying only on `assert expression;` may perform no check at all when build or IDE JVM flags change.

JUnit assertions are methods executed whenever the test method runs, independent of `-ea`:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

assertTrue(count >= 0, "count must not be negative");
```

**Recommendation:** Use Jupiter `Assertions` to check test outcomes. Java `assert` has its own role in application code when a team explicitly enables it and understands its semantics, but it does **not** replace test assertions in modern test suites.

## 8. What Is a Fixture? Separating Setup, Execution, and Cleanup

A **test fixture** consists of the objects, data, and resources needed for a test to run:

- An instance of the service/repository under test.
- An in-memory fake database or record collection.
- Temporary files, temporary directories, or a test clock.
- A mock/fake HTTP gateway or message publisher.
- For integration tests: a managed container, database schema, or test server.

A good fixture must be **easy to construct, independent, properly cleaned up, and independent of execution order**.

Example desired lifecycle:

```text
         Before test group
             @BeforeAll
                 |
       +---------+-----------+
       |                     |
   @BeforeEach A         @BeforeEach B
       |                     |
     @Test A               @Test B
       |                     |
   @AfterEach A          @AfterEach B
       +---------+-----------+
                 |
             @AfterAll
```

The diagram illustrates **lifecycle scope**, not a promise that two tests run in parallel or that A always runs before B. Method execution order is managed by JUnit and should never become a business dependency.

## 9. Annotations Controlling Fixture Lifecycle

JUnit Jupiter has four primary lifecycle annotations:

| Annotation | When Does It Run? | Common Purpose |
| --- | --- | --- |
| `@BeforeAll` | Before test methods of a test container/class | Prepare safely shared expensive resources |
| `@BeforeEach` | Before each test method or matching invocation | Create an **isolated** fixture or reset state |
| `@AfterEach` | After each test method or matching invocation | Close per-test resources, clean up side effects |
| `@AfterAll` | After test methods of the container/class | Close shared resources, release infrastructure |

With `@ParameterizedTest`, each run with a parameter row counts as **one invocation** for lifecycle purposes: `@BeforeEach` and `@AfterEach` run **for each parameter set**. The same applies to `@RepeatedTest`. With `@TestFactory`, lifecycle callbacks attach to the **factory method**, not automatically to each `DynamicTest` produced by the factory.

### 9.1. Typical Lifecycle

```text
                  @BeforeAll
                      |
            Create test instance #1
                      |
                  @BeforeEach
                      |
                  @Test #1
                      |
                  @AfterEach
                      |
            Create test instance #2
                      |
                  @BeforeEach
                      |
                  @Test #2
                      |
                  @AfterEach
                      |
                  @AfterAll
```

The diagram assumes the default `PER_METHOD` lifecycle, with two test methods executed by JUnit in an illustrative order. Test methods are not guaranteed to execute in source-code order.

### 9.2. `@BeforeAll`/`@AfterAll` Must Be `static` by Default

```java
import org.junit.jupiter.api.*;

class CatalogTest {
    @BeforeAll
    static void prepareSharedData() {
        // Prepare only immutable data or safely shared resources.
    }

    @AfterAll
    static void releaseSharedData() {
        // Clean up class-level resources if created.
    }

    @BeforeEach
    void prepareEachTest() {
        // Create/reset fixture per test.
    }

    @AfterEach
    void cleanEachTest() {
        // Clean up resources belonging to the current test.
    }

    @Test
    void acceptsKnownCode() {
        Assertions.assertTrue("SKU-1".startsWith("SKU-"));
    }
}
```

`@BeforeAll`/`@AfterAll` callbacks can be **instance methods** if the test class uses `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`; this rule is explained in section 12.

Lifecycle methods must not be `private`; JUnit has specific visibility and parameter rules. For normal tests, use **package-private** visibility as shown above and let the framework discover them.

## 10. Per-Test Fixtures: Using `@BeforeEach` to Reset Data

In many projects, each test needs its own service instance and dataset. Example:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ShoppingListTest {
    private List<String> items;

    @BeforeEach
    void setUp() {
        items = new ArrayList<>();
    }

    @Test
    void addingAnItemIncreasesCount() {
        items.add("coffee");
        assertEquals(1, items.size());
    }

    @Test
    void newListIsEmpty() {
        assertTrue(items.isEmpty());
    }
}
```

Each test starts with a fresh `ArrayList`. The second test **does not** depend on how many items the first test added, or on the order in which the runner executed them.

### 10.1. When Is `@AfterEach` Needed?

If a fixture is only an `ArrayList` holding no external resources, you may **not need** `@AfterEach`: GC reclaims the object once unreachable. `@AfterEach` is useful when a test creates:

- Application-managed files or directories.
- Sockets, servers, HTTP clients, processes, or executors that must be closed.
- Database transactions that need rollback and connections returned to a pool.
- Global properties, system clock abstractions, or registries whose mutations must be restored.

**Do not add empty teardown methods just to include all four annotations.** Clean up real resources only; never call `System.gc()` or insert arbitrary waits in cleanup.

## 11. `PER_METHOD`: Default Lifecycle and Independence

By default, JUnit Jupiter creates **a new test class instance before each test method** (`TestInstance.Lifecycle.PER_METHOD`). This keeps instance fields from leaking state from one test to another:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PerMethodExample {
    private final List<String> events = new ArrayList<>();

    @Test
    void oneTestCanModifyItsInstance() {
        events.add("created");
        assertEquals(List.of("created"), events);
    }

    @Test
    void anotherTestStartsWithNewInstance() {
        assertTrue(events.isEmpty());
    }
}
```

The two tests above run independently because the two `events` lists belong to **two different test instances**. However, for mutable resources held in `static` fields, singletons, real databases, or external services, the default `PER_METHOD` lifecycle **does not automatically isolate** them.

### 11.1. Does a New Instance Erase All Side Effects?

No. The following can still be shared:

- `static` state and caches/singletons in application code.
- The filesystem, environment variables, JVM system properties, and default locale/timezone.
- A database or message broker containing shared data.
- Network ports, thread pools, and shared external services.

Test isolation design must account for **resources outside the test instance**, not only lifecycle annotations.

## 12. `PER_CLASS`: One Instance for Multiple Tests

When selected:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedFixtureTest {
    // One instance of SharedFixtureTest serves the tests in the class.
}
```

JUnit reuses the **same test class instance** across test methods in that container. This helps when a fixture is expensive to create and safe to share, or when you want `@BeforeAll`/`@AfterAll` to be instance methods:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.*;
import static org.junit.jupiter.api.Assertions.*;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PerClassExample {
    private final List<String> workingData = new ArrayList<>();
    private List<String> referenceData;

    @BeforeAll
    void loadReferenceData() {
        referenceData = List.of("A", "B"); // Immutable snapshot.
    }

    @BeforeEach
    void resetWorkingData() {
        workingData.clear(); // Crucial because the instance is reused.
    }

    @Test
    void addOneItem() {
        workingData.add("A");
        assertEquals(1, workingData.size());
    }

    @Test
    void startEmptyOnEveryTest() {
        assertTrue(workingData.isEmpty());
        assertEquals(2, referenceData.size());
    }

    @AfterAll
    void releaseReferenceData() {
        referenceData = null;
    }
}
```

**Trade-off:** If test A mutates instance fields and test B observes that state, test B becomes order-dependent. Therefore `PER_CLASS` should not become a project-wide default just to save cheap object allocations.

### 12.1. Changing the Project-Wide Default

JUnit Jupiter supports configuration:

```properties
# src/test/resources/junit-platform.properties
junit.jupiter.testinstance.lifecycle.default = per_method
```

`per_method` is already the standard default; the example simply clarifies the key. You can switch to `per_class`, but if IDEs and CI use different defaults, tests may behave inconsistently. If you change it, manage `junit-platform.properties` in the repository and verify parallel safety.

### 12.2. Parallel Execution and Shared Mutable State

When parallel execution is enabled, `PER_CLASS` tests can concurrently access mutable instance fields; tests with `static` shared state suffer the same issue. Choose one of the following strategies:

1. Prefer immutable state or per-test fixtures.
2. Partition resources by test ID.
3. Use JUnit's execution/resource locking configuration when serialization is genuinely needed.
4. Use synchronization only when the test is verifying concurrency or infrastructure requires sharing.

Never "fix" test races by adding `Thread.sleep(...)` to "wait until it is probably done."

## 13. Modern Cleanup: `@TempDir`, `@AutoClose`, and `try-with-resources`

### 13.1. `@TempDir` Creates an Isolated Directory per Test

JUnit Jupiter provides the built-in `@TempDir` extension, which can inject a `Path`:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import static org.junit.jupiter.api.Assertions.*;

class ExportTest {
    @Test
    void writesReportToTemporaryDirectory(@TempDir Path tempDir)
            throws Exception {

        Path report = tempDir.resolve("report.txt");
        Files.writeString(report, "OK");

        assertTrue(Files.isRegularFile(report));
        assertEquals("OK", Files.readString(report));
    }
}
```

`@TempDir` creates a temporary directory for the annotated scope and **cleans it up automatically by default**. When injected as a test method parameter as above, each test gets its own directory. `@TempDir` can also be used on certain lifecycle parameters and fields; its scope widens when declared at the class level.

Do not hardcode paths like `/tmp/shared-test-output` across tests: files can be deleted or overwritten during parallel runs. Do not leave sensitive files inside temporary directories merely assuming CI will wipe them later.

### 13.2. `@AutoClose` for Resource Fields

JUnit Jupiter offers `@AutoClose` to automatically invoke `close()` on a field at the end of the appropriate lifecycle:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.AutoClose;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ExecutorTest {
    @AutoClose
    private final ExecutorService executor =
            Executors.newSingleThreadExecutor();

    @Test
    void executesTask() throws Exception {
        assertEquals("done", executor.submit(() -> "done").get());
    }
}
```

With a `PER_METHOD` fixture, this resource is created for a single test instance and closed when that instance's lifecycle ends. A `static` field annotated with `@AutoClose` typically has class scope and closes at the matching lifecycle phase.

Do not let multiple dependent resources rely on an arbitrary assumed closing order among multiple `@AutoClose` fields in the same class. When closing order matters, write explicit ordered cleanup or manage them within a single `try-with-resources`.

### 13.3. `try-with-resources` Directly Inside the Test

If a resource is only needed within a single test body, you may not need lifecycle callbacks at all:

```java
@Test
void readsFromStream() throws Exception {
    try (var stream = new java.io.ByteArrayInputStream(
            new byte[] {1, 2, 3})) {
        assertEquals(1, stream.read());
    }
}
```

An independent test that manages its own resource keeps usage scope crystal clear; do not "shove every resource into `@BeforeAll`" just because lifecycle annotations exist.

## 14. `@Nested` and Context-Based Fixtures

`@Nested` lets you group tests by business context. A nested test class (non-static inner class) shares the outer class's fixture and can add its own setup:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.*;
import static org.junit.jupiter.api.Assertions.*;

class CartTest {
    private List<String> cart;

    @BeforeEach
    void createEmptyCart() {
        cart = new ArrayList<>();
    }

    @Test
    void cartStartsEmpty() {
        assertTrue(cart.isEmpty());
    }

    @Nested
    class WhenCartContainsOneItem {
        @BeforeEach
        void addFirstItem() {
            cart.add("tea");
        }

        @Test
        void countIsOne() {
            assertEquals(1, cart.size());
        }

        @Test
        void firstItemIsTea() {
            assertEquals("tea", cart.getFirst());
        }
    }
}
```

In a nested test, `CartTest.createEmptyCart()` runs before the inner class's `addFirstItem()` callback. Both nested tests still receive independent per-method fixtures; `countIsOne()` does not add an item for `firstItemIsTea()` to reuse.

**Do not** use `@Nested` to build chained dependent test workflows like "register → login → checkout" where each step relies on side effects from the previous test. For real integration workflows, combine the steps into **one test scenario** with explicit setup/cleanup or design independent state.

## 15. `@ParameterizedTest` and Per-Invocation Lifecycle

Parameterized tests reduce duplication when the same behavior must be tested across multiple datasets:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.*;

class QuantityValidationTest {
    private int setupCalls;

    @BeforeEach
    void prepareFixture() {
        setupCalls = 1;
    }

    @ParameterizedTest
    @CsvSource({
        "0, true",
        "1, true",
        "-1, false"
    })
    void acceptsOnlyNonNegativeQuantity(int quantity, boolean expected) {
        assertEquals(1, setupCalls);
        assertEquals(expected, quantity >= 0);
    }
}
```

JUnit executes `@BeforeEach` for **each invocation** corresponding to each row; under the default `PER_METHOD` lifecycle, each invocation also gets its own test instance. Do not allow one parameter row to mutate a `static` cache and make subsequent rows depend on it.

Common argument sources:

- `@ValueSource`: single values of the same type such as `ints`, `strings`.
- `@CsvSource`: multiple values per invocation.
- `@MethodSource`: factory providing arguments, suitable for complex cases.
- `@NullSource` and `@EmptySource`: add `null` or empty-collection/string cases for compatible types.

JUnit 6 also supports **parameterized classes**, though this section focuses on the established `@ParameterizedTest` API; there is no need to use experimental features simply to parameterize tests.

## 16. Built-In Dependency Injection in JUnit Jupiter

JUnit Jupiter has built-in parameter resolution for specific types such as `TestInfo` and `TestReporter`, or `@TempDir Path`. Do not assume Jupiter automatically constructs arbitrary constructor or test-method parameters from an application DI container.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInfo;
import static org.junit.jupiter.api.Assertions.*;

class MetadataTest {
    @BeforeEach
    void logDescription(TestInfo testInfo) {
        assertNotNull(testInfo.getDisplayName());
    }

    @Test
    void testHasMetadata(TestInfo testInfo) {
        assertFalse(testInfo.getDisplayName().isBlank());
    }
}
```

To inject repositories, fake HTTP clients, clocks, or domain dependencies, projects commonly use **constructor/manual wiring** in the fixture or an explicitly configured JUnit `Extension`/integration test framework. You do not need to put every unit test inside Spring or a container just to instantiate ordinary Java objects.

## 17. Testing Time: `assertTimeout`, `@Timeout`, and Simulated Clocks

There are two **distinct** needs: testing logic that uses time, and bounding test execution duration.

### 17.1. `assertTimeout` Measures Elapsed Time Without Preemption

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class TimeoutExample {
    @Test
    void finishesQuickly() {
        assertTimeout(Duration.ofSeconds(2), () -> {
            String text = "hello".toUpperCase();
            assertEquals("HELLO", text);
        });
    }
}
```

`assertTimeout` executes the code on the **same thread calling the assertion**, then evaluates the elapsed duration. If the code hangs past the limit, it **does not stop immediately** at the timeout; therefore, real timeouts on network/database clients are still needed when tests perform I/O.

### 17.2. `assertTimeoutPreemptively` Comes with Thread Caveats

`assertTimeoutPreemptively` can run the code under test on **another thread** to fail sooner when the timeout expires. This is hazardous when tests rely on `ThreadLocal`, transaction contexts, request contexts, or frameworks with thread-bound state. After timing out, the invoked work might still keep running if it does not cooperate with interruption.

Specifically, in tests using `ThreadLocal`-managed transactions, executing on another thread can run operations outside the test transaction and cause real side effects. Do not pick preemptive timeouts just because they "fail faster" without checking how contexts are managed.

### 17.3. `@Timeout` at Method Scope

```java
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class DeadlineTest {
    @Test
    @Timeout(value = 500, unit = TimeUnit.MILLISECONDS)
    void completesWithinDeadline() {
        // Logic under test.
    }
}
```

By default, `@Timeout` uses **seconds** if `unit` is omitted. Thread mode and timeout defaults can be configured per the User Guide. For I/O deadlines, adding the annotation alone does not guarantee that underlying connections or queries are cancelled cleanly.

### 17.4. For Date/Time Logic, Use `Clock.fixed` Instead of `Thread.sleep`

Tests for expiration logic should control **the instant in time**, rather than waiting for the real clock to tick past a threshold:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ExpirationTest {
    @Test
    void tokenExpiresAtBoundary() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-27T12:00:00Z"),
                ZoneOffset.UTC);
        Instant deadline = Instant.parse("2026-11-27T12:00:00Z");

        assertFalse(Instant.now(clock).isBefore(deadline));
    }
}
```

In production code, inject `Clock` into the service under test and compare instants per the contract. Do not fake time by changing the JVM's global default timezone when only a single service needs `Instant.now()`.

## 18. `Assumptions`, `@Disabled`, and `@Tag`: Distinguishing Skipped from Failed

### 18.1. Assumptions Cause a Test to Be Aborted

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.junit.jupiter.api.Assertions.*;

class EnvironmentTest {
    @Test
    void requiresExplicitIntegrationEnvironment() {
        assumeTrue(
                "true".equals(System.getenv("RUN_INTEGRATION_TESTS")),
                "Integration environment not enabled");

        // Runs only when the condition is satisfied.
        assertTrue(true);
    }
}
```

When an assumption is false, the invocation is reported as **aborted**, not a normal assertion failure. Never use assumptions to mask business failures: e.g., "if the result is wrong, skip the test," which renders the test incapable of proving correctness.

### 18.2. `@Disabled` and `@Tag`

```java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class TestCategories {
    @Test
    @Tag("unit")
    void fastLogicTest() {
        // Runs in the unit test suite.
    }

    @Test
    @Tag("integration")
    void databaseIntegrationTest() {
        // Requires a configured integration environment.
    }

    @Test
    @Disabled("Issue TEST-123: updating fixture for the new contract")
    void temporarilyUnavailableTest() {
        // Must be re-enabled per plan, not forgotten.
    }
}
```

`@Tag` helps filter test groups in builds/CI; it **does not by itself guarantee** whether a test has side effects. `@Disabled` should include a **reason and a resolution plan**, not be used as a default way to keep a failing pipeline green.

## 19. Execution Order and Parallel Tests: Do Not Rely on "Test A Runs First"

In JUnit Jupiter, default test method ordering uses an algorithm that is **deterministic yet intentionally non-obvious**. Do not assume source-code order is execution order.

**Good design:**

- Each test prepares its own required data.
- No test expects an earlier test to create records for it.
- Do not use `static` mutable state as a single shared data source.
- When integration tests share a DB, create isolated namespaces/transactions, clean up, and prevent conflicts.
- Under parallel execution, shared resources must be thread-safe or explicitly coordinated.

JUnit offers `@TestMethodOrder` and `@Order` for cases that **genuinely require ordering**, but in ordinary unit tests, **eliminating order dependencies** makes tests resilient and runnable in isolation.

### 19.1. A Common Source of Flaky Tests

```java
// Anti-pattern: mutable shared state across test methods.
static final List<String> shared = new ArrayList<>();

@Test
void stepOne() {
    shared.add("created");
}

@Test
void stepTwo() {
    assertEquals("created", shared.getFirst());
}
```

If `stepTwo()` runs alone, it fails. In a full suite run, it may pass or fail depending on execution order. The fix is to **move state preparation into each test's own fixture**, rather than slapping `@Order(1)`/`@Order(2)` on them to paper over unnecessary coupling.

### 19.2. Parallel Execution Is Not Free

JUnit Jupiter supports configurable parallel execution. Enabling parallelism exposes issues such as:

- Tests writing to the same file path.
- Data in the same DB table without partitioning keys.
- Global system properties, locale, or timezone altered and left unrestored.
- Singletons or mocks holding mutable state across tests.

Do not turn on parallel execution suite-wide simply because core counts increased; verify fixture isolation and resource constraints first. Separate **fast, independent unit tests** from **integration tests with external state**.

## 20. Boundary Between Unit Tests, Integration Tests, and Mocking Libraries

JUnit Jupiter handles **test discovery, execution, assertions, and lifecycle**; it does not automatically create mocks for dependencies. Libraries such as Mockito (if a project chooses to use one) are **separate dependencies**, not bundled merely by declaring `junit-jupiter`.

| Test Type | Purpose | Typical Fixture |
| --- | --- | --- |
| **Unit test** | Behavior of a business unit and edge cases | Fresh objects, fakes/stubs, `Clock.fixed`, in-memory collections |
| **Integration test** | Interaction with a database, HTTP, filesystem, or framework | Test database/service/container, fixture cleanup, and timeouts |
| **End-to-end test** | Scenario spanning multiple components | Dedicated test environment, cleanable data, workflow coordination |

Do not mock `List`, `BigDecimal`, or simple value objects just to follow a "pure testing rule." Stubs/mocks make sense when you need to **control an external dependency or observe a contract-significant interaction**.

### 20.1. Do Not Assert Unnecessary Implementation Details

If the business requirement only asks for the right invoice total, asserting private-method call counts or internal calculation step order makes harmless refactoring break the test. Prefer **public outputs and side effects**; check interactions only when they are truly part of the contract, such as calling a payment gateway **once** to prevent duplicate charges.

### 20.2. Resetting a Fixture Does Not Reset the Whole System

Creating a new service in `@BeforeEach` does not roll back database rows. Integration tests require an appropriate strategy: transactions/rollbacks, isolated schemas, unique test identifiers, or reliable cleanup. When using real containers or services, configure timeouts and prevent resource leaks across exception paths.

## 21. Complete Project Example: Invoice Total Calculation

The following example uses Java 27 and **JUnit Jupiter 6.1.3** as shown in `pom.xml` in section 2. There are two Java files: a production class and a test class. The test suite demonstrates `@BeforeEach`, assertions, exception checking, `@ParameterizedTest`, and `@TempDir`.

### 21.1. Application Code: `src/main/java/example/pricing/InvoiceCalculator.java`

```java
package example.pricing;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class InvoiceCalculator {
    public BigDecimal total(
            BigDecimal unitPrice, int quantity, BigDecimal shipping) {

        Objects.requireNonNull(unitPrice, "unitPrice");
        Objects.requireNonNull(shipping, "shipping");

        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                    "unitPrice must be non-negative");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException(
                    "quantity must be non-negative");
        }
        if (shipping.signum() < 0) {
            throw new IllegalArgumentException(
                    "shipping must be non-negative");
        }

        return unitPrice
                .multiply(BigDecimal.valueOf(quantity))
                .add(shipping)
                .setScale(2, RoundingMode.HALF_UP);
    }
}
```

**Illustrative contract:** quantity is a non-negative integer; unit price and shipping are non-negative; the result always has **scale 2**, rounded `HALF_UP`. Do not mix `double` into monetary math, as it loses the decimal precision defined by `BigDecimal`.

### 21.2. Test Code: `src/test/java/example/pricing/InvoiceCalculatorTest.java`

```java
package example.pricing;

import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.*;

@DisplayName("Invoice calculation")
class InvoiceCalculatorTest {
    private InvoiceCalculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new InvoiceCalculator();
    }

    @Test
    void computesTotalOfItemsAndShipping() {
        BigDecimal total = calculator.total(
                new BigDecimal("10.00"),
                2,
                new BigDecimal("2.50"));

        assertEquals(new BigDecimal("22.50"), total);
    }

    @Test
    void roundsToTwoDecimalPlaces() {
        BigDecimal total = calculator.total(
                new BigDecimal("0.335"),
                3,
                BigDecimal.ZERO);

        assertAll("rounded total",
                () -> assertEquals(new BigDecimal("1.01"), total),
                () -> assertEquals(2, total.scale()));
    }

    @ParameterizedTest
    @CsvSource({
        "0, 2.00",
        "1, 12.00",
        "3, 32.00"
    })
    void computesMultipleQuantities(int quantity, String expected) {
        BigDecimal total = calculator.total(
                new BigDecimal("10.00"),
                quantity,
                new BigDecimal("2.00"));

        assertEquals(new BigDecimal(expected), total);
    }

    @Nested
    class InvalidInputs {
        @Test
        void rejectsNegativeQuantity() {
            IllegalArgumentException ex = assertThrowsExactly(
                    IllegalArgumentException.class,
                    () -> calculator.total(
                            new BigDecimal("10.00"),
                            -1,
                            BigDecimal.ZERO));

            assertEquals("quantity must be non-negative", ex.getMessage());
        }

        @Test
        void rejectsNullUnitPrice() {
            assertThrowsExactly(
                    NullPointerException.class,
                    () -> calculator.total(null, 1, BigDecimal.ZERO));
        }
    }

    @Test
    void writesAReportInAnIsolatedDirectory(@TempDir Path tempDir)
            throws Exception {

        BigDecimal total = calculator.total(
                new BigDecimal("10.00"),
                2,
                new BigDecimal("2.50"));

        Path report = tempDir.resolve("invoice.txt");
        Files.writeString(report, total.toPlainString());

        assertTrue(Files.exists(report));
        assertEquals("22.50", Files.readString(report));
    }
}
```

Expected outcome when running `mvn test`: tests in `InvoiceCalculatorTest` and its nested class pass. The execution count includes multiple invocations of the parameterized test; **do not assume one method corresponds to exactly one test case in the report**.

### 21.3. Principles Demonstrated in the Example

1. `@BeforeEach` creates a fresh `InvoiceCalculator` per invocation, avoiding retained state between tests.
2. `assertEquals` checks **both value and scale** per the `BigDecimal` contract.
3. `assertAll` reports multiple failures related to a single result when needed.
4. `assertThrowsExactly` and checking `message` prove the exact validation path.
5. `@ParameterizedTest` checks multiple quantities with minimal duplication; the fixture still runs each time.
6. `@Nested` groups invalid-input scenarios without order dependencies.
7. `@TempDir` provides an isolated directory with cleanup, avoiding hardcoded file paths.
8. `@AfterEach` is not needed in the demo because `InvoiceCalculator` holds no closeable resources and JUnit manages the temp dir.

**Limitation:** `mvn test`/`./gradlew test` can only run in an environment with JDK 27, compatible build tools/dependencies, and artifact resolution available. The example uses no Java 27 preview features.

## 22. Advanced Fixtures: Failed Cleanup and Lifecycle Order

In integration tests using real resources, consider **partially completed setup**. For example, a test creates a temporary file successfully, but opening a database connection fails. Cleanup must tolerate uninitialized state instead of throwing `NullPointerException` and masking the original cause.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class SafeCleanupExample {
    private Path temporaryFile;

    @BeforeEach
    void prepare() throws IOException {
        temporaryFile = Files.createTempFile("fixture-", ".txt");
        // If a subsequent setup step fails, the file still needs cleanup.
    }

    @AfterEach
    void clean() throws IOException {
        if (temporaryFile != null) {
            Files.deleteIfExists(temporaryFile);
        }
    }
}
```

This example **illustrates lifecycle only** and contains no `@Test`. For new filesystem tests, `@TempDir` from section 13 is usually better than creating temporary files manually. When resource cleanup requires a specific order, close them inside a single explicitly ordered method.

### 22.1. Multiple Lifecycle Methods in the Same Class

JUnit Jupiter **does not guarantee** an intuitive execution order among multiple `@BeforeEach` methods in **the same class**. Likewise, the order of multiple `@AfterEach` methods is not guaranteed to be the "reverse of `@BeforeEach` methods with similar names."

**Do not write** mutually dependent callbacks like this:

```java
@BeforeEach
void createConnection() { /* ... */ }

@BeforeEach
void prepareSchema() { /* Depends on createConnection(). */ }
```

Instead, use a single callback with explicit ordering:

```java
@BeforeEach
void prepareDatabaseFixture() {
    createConnection();
    prepareSchema();
}
```

`createConnection` and `prepareSchema` are illustrative. In real integration tests, ensure appropriate closing, rollback, or schema reset at the corresponding scope.

### 22.2. Lifecycle Inheritance from Superclasses

When a test extends a base test class, `@BeforeEach` callbacks from the superclass run **before** subclass callbacks per JUnit rules; subclass `@AfterEach` callbacks run **before** superclass cleanup callbacks. Even so, avoid deep fixture inheritance hierarchies just to reuse a few setup lines: it makes lifecycle flow harder to follow.

Composition, helper methods, `@TempDir`, `@AutoClose`, and extensions are usually clearer once fixtures grow complex.

### 22.3. Assertions Inside Fixtures

Not every assertion must live in `@Test`; a fixture may verify a necessary precondition. However, if `@BeforeEach` contains **business logic under test**, a single setup failure causes many tests to fail together without isolating individual behaviors.

Prefer:

- Setup to put data into a controlled state.
- Test body to verify the contract under test.
- Teardown to release the exact resources acquired.

## 23. Common Mistakes and How to Fix Them

| Mistake | Problem | Solution |
| --- | --- | --- |
| Calling a method with no assertions | Test can pass even on wrong output | Check real values, errors, or side effects |
| Using Java `assert` instead of Jupiter Assertions | Disabled when `-ea` is not passed | Use `org.junit.jupiter.api.Assertions` |
| Swapping `expected` and `actual` in `assertEquals` | Confusing failure messages when debugging | `assertEquals(expected, actual)` |
| Using `assertSame` when comparing content | Checks identity instead of value | `assertEquals` |
| Comparing `BigDecimal` with `equals` when only numeric value matters | `10.0` differs from `10.00` in scale | `compareTo` or normalize scale per contract |
| Asserting exact `double` equality when rounding occurs | Test can be flaky or have wrong expectations | Use an appropriate tolerance |
| `assertThrows` lambda includes setup that can throw the same error | Test passes from an exception in the wrong place | Wrap only the call expected to throw |
| Mistaking the trailing argument of `assertThrows` for the exception message | Fails to verify actual error text | Assert `ex.getMessage()` separately |
| Assuming `assertTimeout` aborts a task immediately | Executes on the same thread without preemption | Real I/O timeouts and deliberate timeout strategy |
| Using `assertTimeoutPreemptively` with `ThreadLocal` transactions | Runs on another thread, losing transaction context | Use non-preemptive timeouts or proper context coordination |
| Declaring non-static `@BeforeAll` under default lifecycle | Violates normal callback contract | Use `static` or `@TestInstance(PER_CLASS)` |
| Enabling `PER_CLASS` and leaving mutable state between tests | Tests become order-dependent and race under parallel runs | Reset in `@BeforeEach` or keep `PER_METHOD` |
| Assuming `PER_METHOD` isolates databases and `static` state | Shared external state persists | Use isolated test data, transactions, and cleanup |
| Creating two order-dependent `@BeforeEach` methods | JUnit does not guarantee your assumed order | Merge into one setup method |
| Using `@TempDir` while writing to an external fixed path | Collisions and data leaks across tests | Place files under `tempDir.resolve(...)` |
| Forgetting to close sockets/clients/executors | Resource leaks break subsequent tests | `@AutoClose`, `@AfterEach`, or try-with-resources |
| Using `Thread.sleep` to wait for async work | Flaky due to scheduling and load | Bounded futures/completion conditions |
| Keeping `static` mutable collections as shared input | Tests depend on execution order | Per-test fixtures, immutable reference data |
| Enabling parallel runs with shared DB schemas/file paths | Races and data corruption | Isolation/resource coordination |
| Skipping integration failures via `assumeTrue(false)` | Hides real defects as skipped | Use assumptions only for valid environment requirements |
| `@Disabled` without a reason or tracking | Leaves suite falsely green indefinitely | Include an issue/reason and plan to re-enable |
| Using `org.junit.Test` with Jupiter expecting all annotations to work | Mixes different APIs/engines | Import `org.junit.jupiter.api.Test` |
| Assuming `junit-jupiter` is included in JDK 27 | Missing dependency and test engine | Configure Maven/Gradle and JUnit Platform |
| Using JUnit Vintage for new test suites | Vintage only bridges legacy tests | Write new tests in Jupiter |
| Hardcoding fixtures needing production network/DB | Non-isolated tests, risk of mutating live data | Use test environments and suitable fakes/stubs |
| Running once and concluding tests are not flaky | Fails to test load or order sensitivity | Re-run, randomize order when needed, audit races/clocks |

## 24. Test Quality Review Checklist

1. **Does the test name express behavior and expectation?** Can a reader tell which case is protected?
2. **Is Arrange–Act–Assert clear?** What is the main action and the core assertion?
3. **Can the test fail when the contract is violated?** Would returning a wrong value be caught?
4. **Are `expected` and `actual` in the right order?** Is the comparison value, identity, or numeric tolerance?
5. **Are boundary values, `null`/empty inputs, and exception paths tested?**
6. **Is the `assertThrows` lambda narrow enough?** Should you use `assertThrowsExactly` or inspect `cause/message`?
7. **Do assertions verify observable outcomes?** Avoid merely checking that a method does not throw.
8. **Are per-test fixtures independent?** No reliance on any prior test.
9. **Do `@BeforeEach` and `@AfterEach` have clear responsibilities?** Are setup and cleanup scoped appropriately?
10. **Is `@BeforeAll` used only for safely shareable resources?** Is teardown handled properly?
11. **If using `PER_CLASS`, is shared mutable state reset or guarded?**
12. **Are there multiple order-dependent lifecycle methods in one class?** Combine them when order matters.
13. **Are file/network/executor resources closed with `@TempDir`, `@AutoClose`, or try-with-resources?**
14. **Do parameterized tests have readable data and independent assertions per invocation?**
15. **Do nested tests add clear context rather than creating a sequential dependency on previous tests?**
16. **Are there dependencies on real time, timezone, locale, or randomness?** Inject `Clock`/seeds where appropriate.
17. **Could test timeouts break transaction contexts or leave tasks running after failure?**
18. **Are unit/integration/end-to-end tests and their dependencies properly separated?**
19. **Are JUnit Platform/Jupiter dependencies version-aligned and compatible with Java 27?**
20. **Do `@Disabled` or assumptions hide a product bug that ought to fail?**
21. **Can tests run individually by class/method and in CI without data left over from prior runs?**
22. **When parallel execution is enabled, do shared globals, files, or DB state cause races?**
23. **Are assertion failure messages specific enough to debug without leaking sensitive data?**
24. **Does the build actually execute the tests and fail when assertions fail?** Verify Surefire/Gradle test reports.

## 25. Summary

**JUnit Jupiter** provides a modern testing model for Java 27, with `@Test` to express behaviors under test, `Assertions` to check outcomes, and lifecycle annotations to manage fixtures. Use JUnit Platform with consistently configured Gradle/Maven builds; do not confuse JUnit (an external dependency) with APIs built into the JDK.

For assertions, compare **values** when the contract concerns values, compare **identity** when the contract concerns the same instance, and explicitly verify **exception types/messages** on error paths. `assertAll` and parameterized tests improve structured coverage; they do not replace selecting meaningful scenarios.

For fixtures, **`PER_METHOD` is the default choice for isolating instance state**. `@BeforeEach` creates/resets data per test and `@AfterEach` releases per-test resources; `@BeforeAll`/`@AfterAll` manage wider scopes, while `PER_CLASS` requires care with shared state. Prefer `@TempDir`, `@AutoClose`, and `try-with-resources` where fitting; never rely on test method order or sleeps for synchronization.

A reliable test suite is **independent, repeatable, capable of catching real bugs, and informative enough to guide fixes**. It provides the foundation for mocking, integration tests, mutation testing, and quality workflows in subsequent lessons.

## References

- [JUnit 6.1.3 — Overview](https://docs.junit.org/6.1.3/overview.html) — JUnit Platform, Jupiter, Vintage, and supported Java versions.
- [JUnit 6.1.3 — User Guide (full)](https://docs.junit.org/6.1.3/_exports/junit-user-guide-6.1.3.html) — annotations, assertions, fixtures, nested tests, lifecycle, and extensions.
- [JUnit 6.1.3 — Build Support](https://docs.junit.org/6.1.3/running-tests/build-support.html) — Gradle, Maven, BOM, Surefire, and JUnit Platform launcher.
- [JUnit 6.1.3 — Test Instance Lifecycle](https://docs.junit.org/6.1.3/writing-tests/test-instance-lifecycle.html) — default `PER_METHOD`, `PER_CLASS`, lifecycle configuration.
- [JUnit 6.1.3 — Parameterized Classes and Tests](https://docs.junit.org/6.1.3/writing-tests/parameterized-classes-and-tests.html) — sources and per-invocation lifecycle.
- [JUnit 6.1.3 — Assertions API](https://docs.junit.org/6.1.3/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html) — `assertThrowsExactly`, `assertAll`, timeouts, and verification methods.
- [JUnit 6.1.3 — Test API](https://docs.junit.org/6.1.3/api/org.junit.jupiter.api/org/junit/jupiter/api/Test.html) — test methods and execution ordering rules.
- [JUnit 6.1.3 — AutoClose API](https://docs.junit.org/6.1.3/api/org.junit.jupiter.api/org/junit/jupiter/api/AutoClose.html) — automatic field resource management.
- [JUnit 6.1.3 — Release Notes](https://docs.junit.org/6.1.3/release-notes.html) — changes and stable release status.
- [Java SE 27 — Objects](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html) — `requireNonNull` in illustrative application code.
- [Java SE 27 — Clock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html) — injectable/deterministically testable clock.
- [Java SE 27 — BigDecimal](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html) — exact monetary arithmetic, scale, and rounding.
