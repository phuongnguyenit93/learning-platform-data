# Learning Sequence and Required Java and JUnit Foundations

> **Scope:** Overview article for `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. The goal is to build the Java and JUnit foundation needed to practice **test doubles and Mockito** in Java unit tests: isolating dependencies, stubbing, argument matchers, `verify`, and `ArgumentCaptor`; while also knowing when interaction testing is necessary and how to avoid writing brittle tests during refactoring.

Mockito is only helpful once you know **which object is under test, which behavior needs asserting, and which dependencies need replacing**. Therefore, you should be able to write plain JUnit unit tests before creating mocks.

## 1. Outcomes Required Before Deepening Mockito Practice

After this lesson, you should be able to:

1. Read and write small Java classes with `interface` declarations, constructors, methods, exceptions, and object collaborations.
2. Organize production source and test source, run tests with Maven or Gradle, and interpret pass/fail results.
3. Write JUnit Jupiter unit tests following **Arrange – Act – Assert**, verifying outcomes and exceptions without Mockito.
4. Identify what the **system under test (SUT)** is, what its dependencies are, and use constructor injection so dependencies can be swapped in tests.
5. Make a preliminary distinction between *stub, fake, mock, and spy*; know when state assertions suffice and when interaction `verify` is needed.

A good unit test must first answer: **what inputs are supplied, what behavior is expected, and what outcome proves that expectation?** Mocking tools are the last implementation choice.

## 2. Recommended Learning Sequence

| Stage | Core focus | Practice exercise proving readiness |
| --- | --- | --- |
| 1. Tooling and basic Java | JDK, IDE, Maven/Gradle, packages, classes, methods, data types | Run a Java program and a passing JUnit test |
| 2. Object modeling | `interface`, constructors, `final`, `private`, exceptions, collections, lambdas | Write `CheckoutService` accepting a `ShippingFeePolicy` via constructor |
| 3. Unit testing with JUnit | `@Test`, assertions, `assertThrows`, test naming, Arrange–Act–Assert | Test valid and invalid-input branches without using Mockito |
| 4. Designing seams | SUT, dependencies, dependency injection, side effects | Replace the shipping fee policy with a simple implementation in tests |
| 5. Basic Mockito | `@Mock`, `MockitoExtension`, `when(...).thenReturn(...)`, `verify(...)` | Replace the same dependency with a mock and verify SUT behavior |
| 6. Selective Mockito | `any`/`eq`, `ArgumentCaptor`, `spy`, interaction testing, and refactoring | Verify only interactions that are part of the requirement; avoid verifying every internal call |

Following this sequence separates three commonly confused error categories: **Java/design errors**, **JUnit assertion errors**, and **Mockito configuration or behavior errors**.

```text
Java and object modeling
        ↓
JUnit: verifying results / exceptions
        ↓
Designing SUT with replaceable dependencies
        ↓
Mockito: stubbing → matchers → verify → ArgumentCaptor / spy
        ↓
Evaluating tests after refactor: does it still protect real behavior?
```

## 3. Required Java Knowledge

### 3.1. Language, Objects, and Method Calls

| Topic | What you need to understand for writing tests |
| --- | --- |
| Data types and expressions | Distinguish `int`, `boolean`, `String`, objects; understand return values and branching conditions. |
| Classes, objects, constructors | Know how to construct the SUT, what state is initialized on `new`, and why dependencies should be passed from outside. |
| `interface` and polymorphism | Be able to pass a real implementation, a handwritten stub, or a Mockito mock into the same parameter. |
| Visibility modifiers | Distinguish `public`, package-private, `private`; prefer testing via meaningful public APIs rather than testing `private` details. |
| Exceptions | Distinguish returning a value from throwing `IllegalArgumentException` or domain exceptions. |
| `equals()` and references | `assertEquals` checks equality via `equals()`; `assertSame` checks whether two references point to the exact same object. |
| Collections and generics | Know how to read `List<T>`, `Map<K,V>` and define expected data when a method returns a collection. |
| Lambdas / functional interfaces | Can write concise stubs using lambdas when an interface has a single abstract method. |

You do not need to master all of Java Reflection, concurrency, or bytecode before starting. However, you must understand the difference between **logic belonging to the SUT** and **behavior of objects the SUT calls**.

### 3.2. Running Example: Calculating Order Total

Suppose a service calculates order totals in **cents**, needing to consult a shipping fee policy. We extract the policy into an interface so it can be replaced deliberately during testing.

`src/main/java/training/mocking/ShippingFeePolicy.java`:

```java
package training.mocking;

@FunctionalInterface
public interface ShippingFeePolicy {
    int feeFor(int subtotalInCents);
}
```

`src/main/java/training/mocking/CheckoutService.java`:

```java
package training.mocking;

import java.util.Objects;

public final class CheckoutService {
    private final ShippingFeePolicy shippingFeePolicy;

    public CheckoutService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy = Objects.requireNonNull(shippingFeePolicy);
    }

    public int totalInCents(int subtotalInCents) {
        if (subtotalInCents < 0) {
            throw new IllegalArgumentException("subtotal must be nonnegative");
        }

        return subtotalInCents + shippingFeePolicy.feeFor(subtotalInCents);
    }
}
```

Defining the boundary:

- **SUT:** `CheckoutService`, which decides input validation order and how the total is calculated.
- **Dependency:** `ShippingFeePolicy`, which supplies the shipping fee. Tests for `CheckoutService` do not need to re-test that policy's algorithm.
- **Input:** `subtotalInCents`; **output:** total amount or `IllegalArgumentException`.
- **Replaceable seam:** the object passed into the constructor. No DI framework startup or external system connection is needed.

This is an example of **constructor injection**. If the service instantiates the policy with `new`, calls an external API, or reads a database directly inside itself, tests become much harder to isolate.

## 4. Mastering JUnit Jupiter Before Using Mocks

In this documentation, **JUnit Jupiter** is the testing API of JUnit 5; use `org.junit.jupiter.api.Test`, and do not confuse it with JUnit 4's `org.junit.Test`. The first goal is understanding how tests run automatically, compare expected vs. actual results, and report failures clearly.

| Syntax | Purpose | Example |
| --- | --- | --- |
| `@Test` | Marks a test method. | `@Test void tinhTongDung()` |
| `assertEquals(expected, actual)` | Asserts return value equality. | `assertEquals(11_500, result)` |
| `assertTrue(condition)` / `assertFalse(condition)` | Checks a boolean condition. | `assertTrue(items.isEmpty())` |
| `assertThrows(Type.class, executable)` | Asserts an operation throws the matching exception. | `assertThrows(IllegalArgumentException.class, () -> ...)` |
| `assertAll(...)` | Groups assertions and reports multiple failures in a single run. | Used when multiple properties jointly express one outcome. |
| `@BeforeEach` | Prepares fresh setup before each test. | Creating shared fixtures if repetition genuinely hurts readability. |
| `@ParameterizedTest` | Runs the same rule across multiple data sets. | Paired with `@CsvSource` to test many input/output pairs. |

### 4.1. Writing Tests Without Mockito

`src/test/java/training/mocking/CheckoutServiceTest.java`:

```java
package training.mocking;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CheckoutServiceTest {

    @Test
    void congPhiVanChuyenVaoTamTinh() {
        // Arrange: a simple, test-controlled policy.
        ShippingFeePolicy fixedFee = subtotal -> 1_500;
        CheckoutService service = new CheckoutService(fixedFee);

        // Act
        int actual = service.totalInCents(10_000);

        // Assert
        assertEquals(11_500, actual);
    }

    @Test
    void tuChoiTamTinhAmTruocKhiTinhPhi() {
        ShippingFeePolicy mustNotBeCalled = subtotal -> {
            throw new AssertionError("Policy must not be called");
        };
        CheckoutService service = new CheckoutService(mustNotBeCalled);

        assertThrows(IllegalArgumentException.class,
                () -> service.totalInCents(-1));
    }
}
```

The first test uses a **handwritten stub via lambda**: whenever the service asks for the fee, the stub returns `1_500`. The second test catches a bug if the service calls the dependency before rejecting negative input. Both run independently without Mockito.

Points to note: test names describe behavior, expected values are written explicitly, each test can run standalone, does not depend on execution order, and needs no network or database access.

### 4.2. How to Think When Writing Assertions

Proceed step by step:

1. **Arrange:** create input data, the SUT, and the simplest dependencies sufficient for the scenario.
2. **Act:** invoke one public behavior on the SUT.
3. **Assert:** assert observable outcomes or exceptions. For complex outputs, assert only what is meaningful to the requirement.

A test can contain multiple assertions if they describe the same single outcome. Avoid cramming multiple independent business scenarios into one test, because failures become hard to diagnose.

## 5. Setting Up the Test Execution Environment

**Minimum toolkit:** a JDK supported by the project (you can practice with Java 17), an IDE capable of running JUnit, Maven or Gradle, and the JUnit Jupiter dependency set. When learning Mockito, add `mockito-junit-jupiter`; this artifact provides the `MockitoExtension` integration along with matching Mockito dependencies.

| Component | What to check |
| --- | --- |
| JDK / toolchain | IDE, terminal, and build tool use a Java version compatible with dependency versions. |
| JUnit Jupiter | `org.junit.jupiter:junit-jupiter` is in test scope and the test runner supports JUnit Platform. |
| Mockito | `org.mockito:mockito-junit-jupiter` is in test scope when using `@ExtendWith(MockitoExtension.class)`. |
| Maven | Use a Maven Surefire version supporting JUnit Platform; check for Maven Wrapper if present in the repo. |
| Gradle | Enable `useJUnitPlatform()` for the `test` task; use the corresponding test dependency configuration. |
| File layout | Application code in `src/main/java`; test code in `src/test/java`; same package so examples can access package-visible classes properly. |

Example **Gradle Kotlin DSL** when the project already manages library versions via a BOM or dependency constraints:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-junit-jupiter")
}

tasks.test {
    useJUnitPlatform()
}
```

**Note:** the two dependencies in the example omit explicit versions assuming the project already provides versions via a BOM or dependency constraints. If using a version catalog, reference aliases with declared versions; for a new project, declare compatible versions using the project's convention. Do not copy this snippet verbatim into a project lacking version management and expect the build to succeed.

Run tests using the command for your environment:

```text
Maven:            mvn test
Maven Wrapper:    ./mvnw test       (Windows: .\mvnw.cmd test)
Gradle Wrapper:   ./gradlew test    (Windows: .\gradlew.bat test)
```

Before moving on, run **at least one plain JUnit test**, and intentionally change `assertEquals(11_500, actual)` to a wrong value to observe the expected/actual failure output. Then restore the correct assertion.

## 6. From Handwritten Stubs to Mockito

Once you understand JUnit and constructor injection, you can replace the lambda in the previous example with a Mockito mock. Mockito creates a substitute object for the interface; the test specifies the return value for a call and observes the SUT's behavior.

`src/test/java/training/mocking/CheckoutServiceMockitoTest.java`:

```java
package training.mocking;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceMockitoTest {

    @Mock
    ShippingFeePolicy shippingFeePolicy;

    @Test
    void tinhTongBangPhiDuocCauHinh() {
        when(shippingFeePolicy.feeFor(10_000)).thenReturn(1_500);
        CheckoutService service = new CheckoutService(shippingFeePolicy);

        int actual = service.totalInCents(10_000);

        assertEquals(11_500, actual);
    }

    @Test
    void dauVaoAmKhongDuocGoiChinhSachPhi() {
        CheckoutService service = new CheckoutService(shippingFeePolicy);

        assertThrows(IllegalArgumentException.class,
                () -> service.totalInCents(-1));
        verifyNoInteractions(shippingFeePolicy);
    }
}
```

Reading the example by role:

- `@Mock` creates a **simulated dependency**, while `CheckoutService` is the real SUT under test.
- `MockitoExtension` initializes mocks and integrates with JUnit Jupiter's lifecycle.
- `when(...).thenReturn(...)` is **stubbing**: when the dependency receives the specified call, return a controlled result.
- `assertEquals(...)` verifies the business outcome. In this test, there is no need to add `verify(shippingFeePolicy).feeFor(10_000)` just to prove a call occurred; the return value already covers what needs to be asserted.
- `verifyNoInteractions(...)` on the invalid-input branch is a **meaningful** interaction check: the rule requires not consulting the dependency when input data is invalid.

**Rule to remember:** stubs define *how a dependency will respond*; assertions or `verify` prove *how the SUT behaved*. A stub by itself is not proof that a test passed.

## 7. Distinguishing Test Doubles to Pick the Right Tool

**Test double** is the umbrella term for objects replacing real collaborators during testing.

| Type | Characteristics | Examples and suitable situations |
| --- | --- | --- |
| **Stub** | Returns pre-programmed data to the SUT. | Lambda `subtotal -> 1_500`; used when the test only needs a value from the dependency. |
| **Fake** | Has a simple but working implementation, usually storing state in memory. | `InMemoryOrderRepository`; suitable when simulating save/find operations across multiple scenarios. |
| **Mock** | Substitute object capable of configuring responses and verifying interactions. | Mockito `@Mock ShippingFeePolicy`; useful at integration boundaries or when requirements mandate sending a command to a collaborator. |
| **Spy** | Wraps a real object and calls real behavior by default while allowing observation/stubbing. | Useful in special cases requiring part of real behavior; be cautious because `when(spy.method())` stubbing can run the real method during setup. |

A handwritten fake or stub sometimes makes a test easier to read than a mock. Choose the approach with minimal setup that still makes the protected behavior clear.

### Next Learning Path in the Module

1. **Stubbing:** use `when(...).thenReturn(...)`; explore `thenThrow(...)`, `doReturn(...).when(...)`, and when not to over-stub.
2. **Argument matchers:** understand `anyString()`, `anyInt()`, `eq(value)`; when a call uses a matcher, all remaining parameters must also be expressed as matchers—for example, `verify(repo).save(eq("A"), anyInt())` instead of mixing `"A"` with `anyInt()`.
3. **Verify:** check commands to send email, persist data, call gateways, or skip calls on validation failure; avoid counting calls if call count is not part of the contract.
4. **ArgumentCaptor:** capture objects passed to a collaborator when inspecting data constructed inside the SUT, such as the contents of a sent `Notification`. If you can check arguments directly with `eq(...)`, a captor is not strictly necessary.
5. **Spy and refactoring:** recognize real behavior of spies, identify tests overly coupled to internal call order or structure, and simplify tests while preserving business requirements.

## 8. Common Mistakes When Getting Started

| Symptom | Cause to check | How to fix |
| --- | --- | --- |
| IDE/build reports no tests found | Mixing JUnit 4 and JUnit Jupiter imports; JUnit Platform or test source set not configured. | Check `org.junit.jupiter.api.Test` import, dependencies, and test runner. |
| `@Mock` remains `null` | Mockito extension not enabled or mocks not initialized. | Use `@ExtendWith(MockitoExtension.class)` in JUnit Jupiter. |
| `UnnecessaryStubbingException` | Unused stub present in the test while Mockito checks strict stubbing. | Remove redundant stubs; declare stubs only in scenarios that need them. |
| `Wanted but not invoked` on `verify` | SUT did not call the collaborator as expected, or test is verifying the wrong mock/arguments. | Re-check the contract and the dependency actually passed into the SUT. |
| `InvalidUseOfMatchersException` | Mixing raw values and argument matchers in the same call, or using matchers in the wrong context. | Use `eq(...)` for concrete arguments alongside `any...()`. |
| Test fails after refactoring though output is right | Test binds too tightly to call order, invocation counts, or internal methods. | Prefer outcome assertions; verify only interactions explicitly mandated by requirements. |

Do not use mocks to mask design flaws, such as a service with too many unrelated dependencies or a single method that computes, hits the network, and writes data. Separating responsibilities usually makes tests easier to write than any Mockito trick.

## 9. Self-Practice Exercises and Readiness Criteria

**Exercise 1 — Java and JUnit only.** Using `CheckoutService` above, add a test for input `0` with a fixed fee of `500` cents. Expect result `500`. Explain why a lambda in the test is a sufficient stub.

**Exercise 2 — Protecting the error branch.** Temporarily edit `CheckoutService` to call `shippingFeePolicy.feeFor(...)` before checking for negative numbers. Re-run `tuChoiTamTinhAmTruocKhiTinhPhi()` and `dauVaoAmKhongDuocGoiChinhSachPhi()`. Both should catch the violation in different ways: the stub throws `AssertionError`, and Mockito verifies no interactions occurred. Restore the source code after the experiment.

**Exercise 3 — Choosing assertion vs. verify.** Suppose a service calls `NotificationGateway.send(message)` when a transaction completes. If the requirement is **must send exactly one notification**, verifying the call to the gateway is appropriate. If the requirement is only **the returned total is right**, prefer `assertEquals` and do not couple the test to every call to the fee policy.

You are ready to study stubbing and matchers in greater depth when you can answer:

- Which SUT behavior is the test checking? What are the meaningful inputs, outputs, and exceptions?
- Can the test run independently, repeatably, and without connecting to real services?
- Which dependencies can be replaced by simple stubs/fakes, and which genuinely need Mockito mocks?
- When a test fails, can you distinguish an **assertion failure**, a **mock setup error**, and a **production bug**?
- Should a refactor that preserves public behavior break this test? If not, review overly detailed `verify` calls.

**Guiding principle:** learn enough Java to define clear collaboration boundaries, use JUnit to express expectations, and only then use Mockito to control dependencies and verify essential interactions. Test quality lies in the behavior protected, not in the number of mocks or `verify` calls.
