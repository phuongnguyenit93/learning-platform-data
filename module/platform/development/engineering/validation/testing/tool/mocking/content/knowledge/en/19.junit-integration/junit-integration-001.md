# MockitoExtension in the JUnit Jupiter Lifecycle

Mockito helps isolate a Java class's dependencies using mocks, stubs, and spies. JUnit Jupiter (JUnit 5) provides an **extension model** to prepare and clean up resources across each test's lifecycle. `MockitoExtension` is the bridge between the two libraries: it processes Mockito annotations, supplies mocks for certain parameters, and manages the Mockito session around each test.

Instead of manually calling `MockitoAnnotations.openMocks(this)` and remembering to close resources, we typically only need to register:

```java
@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;
}
```

As a result, `@Mock` fields are ready **before `@BeforeEach` runs**; after each test, the extension completes session management and checks for certain stubbing issues, such as unused stubs. However, the extension **does not write assertions for you**, does not prove business logic is correct, and does not replace dependency injection design.

> Key rule: **JUnit Jupiter orchestrates the lifecycle; MockitoExtension manages mocks; the business object under test should still be a real instance.**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Configure JUnit Jupiter with `mockito-junit-jupiter` and register `@ExtendWith(MockitoExtension.class)`.
2. Understand the order of `@BeforeEach`, test execution, `@AfterEach`, and the `MockitoExtension` callbacks.
3. Declare and use `@Mock`, `@Captor`, `@Spy`, and `@InjectMocks` in a Jupiter test class.
4. Distinguish between **field** mocks and mocks created from **`@Mock` parameters** on test/lifecycle methods.
5. Use `when(...).thenReturn(...)`, `assertEquals`, `assertThrows`, and `verify(...)` properly in Arrange–Act–Assert.
6. Recognize `UnnecessaryStubbingException` and stubbing argument mismatches, and configure strictness appropriately.
7. Keep tests independent when using `@ParameterizedTest`, `@Nested`, or `@TestInstance(PER_CLASS)`.
8. Avoid mixing manual Mockito initialization with the extension, and distinguish JUnit 4 setup from JUnit Jupiter setup.

## 2. Division of Roles: What Do JUnit Jupiter and Mockito Each Do?

| Component | Role |
| --- | --- |
| Jupiter `@Test` | Marks a test method |
| `@BeforeEach` | Prepares the fixture before **each test execution** |
| `@AfterEach` | Performs post-test cleanup/additional checks if genuinely needed |
| `@ExtendWith(MockitoExtension.class)` | Registers the extension that manages the Mockito lifecycle |
| `@Mock` | Requests mock creation for a supported field or parameter |
| `@Spy` | Creates a spy with real behavior by default; requires caution around side effects |
| `@Captor` | Prepares an `ArgumentCaptor<T>` |
| `@InjectMocks` | Attempts to inject mocks/spies into the target object |
| `when(...).thenReturn(...)` | Stubs a dependency's response |
| `verify(...)` | Verifies calls sent to a mock |
| `assertEquals`, `assertThrows` | Asserts results/exceptions of the **real SUT** |

The **SUT** (*System Under Test*) is the object being tested. For an ordering service, the SUT is usually the real service; the repository, HTTP client, or message gateway are dependencies replaced with mocks.

`MockitoExtension` makes using mocks convenient, but the essence of a **unit test** remains calling real code on the SUT, controlling its dependencies, and observing the outcome.

## 3. Dependency Configuration for JUnit 5 and Mockito

Example using Gradle Kotlin DSL (`build.gradle.kts`), with compatible versions managed by the project:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:<junit-version>")
    testImplementation("org.mockito:mockito-junit-jupiter:<mockito-version>")
}

tasks.test {
    useJUnitPlatform()
}
```

`<junit-version>` and `<mockito-version>` are **placeholders to be replaced with actual versions**, not literal runnable values. You can use the project's dependency management/BOM instead of declaring versions on each line. The `mockito-junit-jupiter` artifact usually pulls in the required Mockito components; check the dependency graph when managing versions separately.

Key imports:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;
```

Do not mix JUnit 4's `org.junit.Test` with `org.junit.jupiter.api.Test` in the same Jupiter example. Also do not use `@RunWith(MockitoJUnitRunner.class)` to activate `MockitoExtension`: `@RunWith` belongs to JUnit 4's runner model, whereas `@ExtendWith` belongs to Jupiter.

### Where is the extension registered?

```java
@ExtendWith(MockitoExtension.class)
class MyServiceTest {
    // @Mock / @Spy / @Captor / @InjectMocks fields.
}
```

It is usually registered at the **class** level. JUnit 5 also supports registering extensions at other appropriate scopes, but to keep the lifecycle easy to understand while learning, start with the class-level annotation and have each test declare the stubbing it needs.

## 4. Exact Lifecycle of a Test Using MockitoExtension

By default, JUnit Jupiter uses `@TestInstance(TestInstance.Lifecycle.PER_METHOD)`: each test method receives a new test class instance. On each test run, the simplified flow is as follows:

```mermaid
flowchart TD
    A["JUnit creates test instance (default PER_METHOD)"] --> B["MockitoExtension: before each test"]
    B --> C["Initialize @Mock/@Spy/@Captor fields and session"]
    C --> D["User's @BeforeEach"]
    D --> E["@Test or one @ParameterizedTest invocation"]
    E --> F["User's @AfterEach"]
    F --> G["MockitoExtension: after each test"]
    G --> H["Finish session, enforce strict stubbing, and clean up"]
```

In Jupiter's callback model:

- The extension's `BeforeEachCallback` runs **before** user `@BeforeEach` methods.
- The extension's `AfterEachCallback` runs **after** user `@AfterEach` methods.
- `MockitoExtension` manages annotations/mock sessions during that span; exact implementation details depend on the Mockito version.
- Parameters annotated with `@Mock` can be supplied by the extension to supported Jupiter methods.

Direct consequence:

```java
@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;
    RegistrationService service;

    @BeforeEach
    void setUp() {
        // Both mocks have already been initialized by MockitoExtension.
        service = new RegistrationService(accounts, welcomes);
    }
}
```

This snippet shows that both `@Mock` fields are ready when `@BeforeEach` begins; the constructor receives the exact dependencies the test will use in each scenario.

### @BeforeAll is not equivalent to @BeforeEach

`@BeforeAll` runs before test invocations, **not** after the step where the extension prepares `@Mock` fields for a specific test. Do not construct an SUT that depends on `@Mock` fields inside `@BeforeAll` expecting the mocks to be ready. Under JUnit's default mode, `@BeforeAll` is typically static; construct the SUT in `@BeforeEach` or directly inside each `@Test`.

## 5. Practical Example: Account Registration with Two Dependencies

Let's build a Java 17 use case: verify an email does not already exist, save the new account, and send a welcome notification. The repository and notification gateway may touch a database or network, so in unit tests they are mocks.

### 5.1. Production code

```java
record RegistrationRequest(String email, String plan) {}
record RegistrationReceipt(String memberId, String email) {}

interface AccountRepository {
    boolean existsByEmail(String email);
    String create(String email, String plan);
}

interface WelcomeGateway {
    void sendWelcome(String email, String memberId);
}

final class DuplicateEmailException extends RuntimeException {
    DuplicateEmailException(String email) {
        super("Email already exists: " + email);
    }
}

final class RegistrationService {
    private final AccountRepository accounts;
    private final WelcomeGateway welcomes;

    RegistrationService(
            AccountRepository accounts,
            WelcomeGateway welcomes) {
        this.accounts = java.util.Objects.requireNonNull(accounts);
        this.welcomes = java.util.Objects.requireNonNull(welcomes);
    }

    RegistrationReceipt register(RegistrationRequest request) {
        if (request == null
                || request.email() == null || request.email().isBlank()
                || request.plan() == null || request.plan().isBlank()) {
            throw new IllegalArgumentException("Invalid registration");
        }

        if (accounts.existsByEmail(request.email())) {
            throw new DuplicateEmailException(request.email());
        }

        String memberId =
                accounts.create(request.email(), request.plan());
        if (memberId == null || memberId.isBlank()) {
            throw new IllegalStateException("Missing member ID");
        }

        welcomes.sendWelcome(request.email(), memberId);
        return new RegistrationReceipt(memberId, request.email());
    }
}
```

**Business contract to verify:**

1. Invalid input must be rejected before calling any port.
2. If the email already exists, do not create another account and do not send a welcome message.
3. On success: save the exact email/plan and send the welcome message to the right email with the newly created ID.
4. If the repository fails or returns a blank ID, do not send a success notification.

### 5.2. Complete JUnit Jupiter + MockitoExtension test class

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;

    RegistrationService service;

    @BeforeEach
    void setUp() {
        // @Mock fields are already initialized when @BeforeEach starts.
        service = new RegistrationService(accounts, welcomes);
    }

    private RegistrationRequest validRequest() {
        return new RegistrationRequest("lan@example.test", "PRO");
    }

    @Test
    void registersAccountAndNotifiesCorrectRecipient() {
        when(accounts.existsByEmail("lan@example.test"))
                .thenReturn(false);
        when(accounts.create("lan@example.test", "PRO"))
                .thenReturn("M-42");

        RegistrationReceipt actual =
                service.register(validRequest());

        assertEquals(
                new RegistrationReceipt("M-42", "lan@example.test"),
                actual);
        verify(accounts).existsByEmail("lan@example.test");
        verify(accounts).create("lan@example.test", "PRO");
        verify(welcomes).sendWelcome("lan@example.test", "M-42");
    }

    @Test
    void duplicateEmailSkipsCreationAndNotification() {
        when(accounts.existsByEmail("lan@example.test"))
                .thenReturn(true);

        assertThrows(DuplicateEmailException.class,
                () -> service.register(validRequest()));

        verify(accounts).existsByEmail("lan@example.test");
        verify(accounts, never()).create(
                "lan@example.test", "PRO");
        verifyNoInteractions(welcomes);
    }

    @Test
    void invalidRequestDoesNotCallDependencies() {
        RegistrationRequest invalid =
                new RegistrationRequest("", "PRO");

        assertThrows(IllegalArgumentException.class,
                () -> service.register(invalid));

        verifyNoInteractions(accounts, welcomes);
    }

    @Test
    void repositoryFailureSkipsNotification() {
        when(accounts.existsByEmail("lan@example.test"))
                .thenReturn(false);
        when(accounts.create("lan@example.test", "PRO"))
                .thenThrow(new IllegalStateException("Database unavailable"));

        assertThrows(IllegalStateException.class,
                () -> service.register(validRequest()));

        verifyNoInteractions(welcomes);
    }

    @Test
    void blankMemberIdFromRepositorySkipsNotification() {
        when(accounts.existsByEmail("lan@example.test"))
                .thenReturn(false);
        when(accounts.create("lan@example.test", "PRO"))
                .thenReturn("");

        assertThrows(IllegalStateException.class,
                () -> service.register(validRequest()));

        verifyNoInteractions(welcomes);
    }
}
```

There is no need for `MockitoAnnotations.openMocks(this)` in `setUp()`. The extension already initializes the mocks before that method runs. Likewise, when the test finishes, the extension handles cleanup; you do not need to call `Mockito.reset(accounts, welcomes)` after every test.

**Why does each test stub separately inside its own method?** Each scenario defines only the responses it actually needs. This avoids unnecessary stubbing in `@BeforeEach` and makes failure causes easier to read.

### Arrange – Act – Assert/Verify

```text
Arrange: MockitoExtension creates mocks; @BeforeEach constructs the SUT;
         @Test declares stubbing for the specific branch.
Act:     call service.register(request) on the REAL service.
Assert:  check the receipt or exception.
Verify:  check meaningful calls and forbidden side effects.
```

Calling `verify(...)` does not prove that the database actually persisted the record or that an email was actually sent. That is the job of integration/contract tests for the `AccountRepository` and `WelcomeGateway` adapters.

## 6. @Mock on Fields: Lifecycle Tied to Each Test

When you declare:

```java
@Mock AccountRepository accounts;
@Mock WelcomeGateway welcomes;
```

`MockitoExtension` creates the appropriate mocks for each test and assigns them to the fields. Under JUnit's default `PER_METHOD` mode, each test gets a **new test class instance**, so fields are not shared with other tests. Recorded invocations, stubbings, and mock state from a previous test do not carry over to the next test.

The fact that mocks are prepared before `@BeforeEach` is why we can write:

```java
@BeforeEach
void setUp() {
    service = new RegistrationService(accounts, welcomes);
}
```

Each time a test runs, a new service references the mocks belonging to that test execution.

**Do not verify Mockito's mock creation by asserting `accounts != null` in every test**: that is the extension's responsibility. Tests should focus on business behavior, such as asserting the receipt and verifying that the gateway was called with the right arguments.

## 7. @Mock on Parameters: Jupiter's ParameterResolver

`MockitoExtension` also supports creating mocks for **`@Mock`-annotated parameters** on Jupiter-managed methods. When a single test only needs a dependency within method scope, this approach is concise:

The following example creates both mocks from `@Test` parameters instead of declaring `@Mock` fields:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationParameterMockTest {
    @Test
    void parameterMocksAreCreatedPerTest(
            @Mock AccountRepository accounts,
            @Mock WelcomeGateway welcomes) {

        RegistrationService service =
                new RegistrationService(accounts, welcomes);
        when(accounts.create("lan@example.test", "PRO"))
                .thenReturn("M-42");

        RegistrationReceipt actual = service.register(
                new RegistrationRequest("lan@example.test", "PRO"));

        assertEquals("M-42", actual.memberId());
        verify(welcomes).sendWelcome("lan@example.test", "M-42");
    }
}
```

In this example, the mocks serve only that test method. `accounts.existsByEmail(...)` is not stubbed, so by the default return value of a boolean mock it returns `false`; if you want the scenario to explicitly state the "does not exist yet" state, you can stub `false` explicitly inside the method. Here, the goal is to demonstrate **parameter injection**, not to test every branch.

### Can @Mock be used on @BeforeEach?

```java
@BeforeEach
void setup(@Mock AuditGateway audit) {
    // audit is a mock supplied for this @BeforeEach invocation.
}
```

However, **do not assume** that `@Mock AuditGateway audit` in `@BeforeEach` is the **same instance** as another `@Mock AuditGateway audit` supplied as a parameter to a `@Test`. Each resolution point can receive a separate mock. If both `setUp()` and `@Test` need access to the **same collaborator**, use a `@Mock` field and pass it to the SUT.

This is an important distinction between `MockitoExtension`'s **field injection** and **parameter injection**.

## 8. @Captor with MockitoExtension

`@Captor` lets the extension initialize an `ArgumentCaptor<T>` for the test instead of you calling `ArgumentCaptor.forClass(...)` manually:

```java
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class RegistrationCaptorTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;
    @Captor ArgumentCaptor<String> memberIdCaptor;

    @Test
    void capturesMemberIdSentToWelcomeGateway() {
        when(accounts.create("lan@example.test", "PRO"))
                .thenReturn("M-42");

        RegistrationService service =
                new RegistrationService(accounts, welcomes);
        service.register(
                new RegistrationRequest("lan@example.test", "PRO"));

        verify(welcomes).sendWelcome(
                eq("lan@example.test"),
                memberIdCaptor.capture());

        assertEquals("M-42", memberIdCaptor.getValue());
    }
}
```

Because the first argument uses `eq(...)` and the second uses `capture()` (a Mockito matcher), the rule that **all arguments must use matchers once any matcher is used** is satisfied.

**You do not need a captor** if you only want to assert a single exact value: `verify(welcomes).sendWelcome("lan@example.test", "M-42")` is shorter and clearer. A captor is most useful when the argument is a large DTO or requires multiple assertions after Act.

## 9. @Spy in the Extension Lifecycle

`@Spy` is used when you want a collaborator to mostly run **real methods**, stubbing only part of it:

```java
class GreetingFormatter {
    String format(String email) {
        return "Hello " + email;
    }
}

@ExtendWith(MockitoExtension.class)
class GreetingSpyTest {
    @Spy GreetingFormatter formatter = new GreetingFormatter();

    @Test
    void spyRunsRealMethodWhenNotStubbed() {
        assertEquals(
                "Hello lan@example.test",
                formatter.format("lan@example.test"));
    }
}
```

`@Spy` still lives inside the `MockitoExtension` lifecycle, but it carries different risks than `@Mock`:

- Real methods can read state, hit the network/filesystem, or throw exceptions.
- `when(spy.method(...)).thenReturn(...)` can **execute the real method right during Arrange**.
- To override a call on a spy without running the real method during stubbing, prefer `doReturn(value).when(spy).method(...)`.

Example:

```java
doReturn("Test content")
        .when(formatter).format("lan@example.test");
```

When testing a pure class like `GreetingFormatter`, **instantiating the real object and asserting its output** is usually better than using a spy. Spies are helpful in certain legacy scenarios; they are not the default choice for every collaborator.

## 10. @InjectMocks: Convenient, but Not Full Dependency Injection

`MockitoExtension` processes `@InjectMocks` alongside the other annotations. It attempts to instantiate or obtain the target object and inject matching mocks/spies using the strategies Mockito supports (constructor, setter, field).

```java
@ExtendWith(MockitoExtension.class)
class RegistrationInjectMocksTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;

    @InjectMocks RegistrationService service;

    @Test
    void injectMocksAllowsRunningRealService() {
        when(accounts.create("lan@example.test", "PRO"))
                .thenReturn("M-42");

        RegistrationReceipt result = service.register(
                new RegistrationRequest("lan@example.test", "PRO"));

        assertEquals("M-42", result.memberId());
    }
}
```

This is an example of using `@InjectMocks` on a class whose constructor takes those exact two dependencies. **It does not turn the SUT into a mock**: `RegistrationService` remains a real object that Mockito attempts to wire up.

However, `@InjectMocks` **is not a Spring/CDI container**:

- It does not enforce full framework dependency injection rules.
- It does not guarantee all dependencies are wired if types are missing or ambiguous.
- It does not by itself prove the SUT's invariants hold.
- It can make test configuration harder to follow when constructors have multiple overloads or multiple dependencies share the same type.

For a service with a clear constructor, writing:

```java
@BeforeEach
void setUp() {
    service = new RegistrationService(accounts, welcomes);
}
```

is usually easier to diagnose. You immediately see which exact dependencies the SUT receives.

## 11. STRICT_STUBS: How Does MockitoExtension Validate Stubbing?

In common usage, `MockitoExtension` defaults to **`Strictness.STRICT_STUBS`**. This mode helps catch tests that declare unnecessary stubbings or use stubbings with mismatched arguments.

Example of an error-prone setup:

```java
@BeforeEach
void setUp() {
    service = new RegistrationService(accounts, welcomes);

    // Not every test reaches the email check step.
    when(accounts.existsByEmail("lan@example.test"))
            .thenReturn(false);
}

@Test
void invalidDataIsRejectedEarly() {
    assertThrows(IllegalArgumentException.class,
            () -> service.register(
                    new RegistrationRequest("", "PRO")));
}
```

In the invalid-data test, the service throws an exception **before calling the repository**. The stubbing in `@BeforeEach` becomes an **unused stubbing**. After the test finishes, strict stubbing can report:

```text
org.mockito.exceptions.misusing.UnnecessaryStubbingException:
Unnecessary stubbings detected.
```

### Preferred fix

Do not stub by default for every test. `@BeforeEach` should only prepare the SUT:

```java
@BeforeEach
void setUp() {
    service = new RegistrationService(accounts, welcomes);
}
```

Then each test declares:

```java
@Test
void registersSuccessfully() {
    when(accounts.create("lan@example.test", "PRO"))
            .thenReturn("M-42");

    RegistrationReceipt result = service.register(
            new RegistrationRequest("lan@example.test", "PRO"));

    assertEquals("M-42", result.memberId());
}
```

If you really want to highlight the "email does not exist" branch, you can add `existsByEmail(...).thenReturn(false)` stubbing inside the **success test itself**. No stub is needed in the invalid-input test, because it does not touch the repository.

### What about argument mismatches?

Suppose a test stubs:

```java
when(accounts.create("lan@example.test", "PRO"))
        .thenReturn("M-42");
```

but production code calls `accounts.create("LAN@EXAMPLE.TEST", "PRO")`. With strict stubbing, Mockito can report a **stubbing argument mismatch** (e.g., `PotentialStubbingProblem`) instead of silently returning a default value. That can indicate an important bug where the wrong argument is being passed.

Before replacing the matcher with `anyString()` just to make the test green, check the business requirements: should the email be preserved as-is, normalized, or treated case-sensitively? Stubbing and verification should protect the contract, not mask discrepancies.

## 12. lenient: A Purposeful Exception, Not a Mute Switch for Warnings

Mockito supports lenient stubbing for cases where you genuinely must share a stub that only some tests use. Configuring a single stubbing:

```java
import static org.mockito.Mockito.lenient;

lenient().when(accounts.existsByEmail("lan@example.test"))
        .thenReturn(false);
```

Or you can adjust strictness at the test-class level via annotation:

```java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.LENIENT)
class LegacyFixtureTest {
    // Apply only when there is a real reason to keep the fixture lenient.
}
```

**Prefer strict stubbing by default**, because it helps surface redundant setup and mismatches. Only use `lenient()` locally when:

1. You have confirmed a shared stubbing has a valid reason to exist.
2. Splitting stubbings per test or writing a clear helper is not suitable.
3. You accept that this stubbing will not receive full strictness warnings.

Do not turn on `LENIENT` across every class just to silence `UnnecessaryStubbingException`. Doing so hides tests whose fixtures have bloated or that no longer use a dependency as before.

## 13. Parameterized Tests: Each Data Set Is One Test Execution

JUnit Jupiter's `@ParameterizedTest` runs a single method with multiple data sets. With `MockitoExtension`, each invocation goes through the required lifecycle callbacks:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class RegistrationValidationTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;

    @ParameterizedTest
    @ValueSource(strings = {"", "   "})
    void blankEmailIsRejectedBeforeCallingPorts(String invalidEmail) {
        RegistrationService service =
                new RegistrationService(accounts, welcomes);

        assertThrows(IllegalArgumentException.class,
                () -> service.register(
                        new RegistrationRequest(invalidEmail, "PRO")));

        verifyNoInteractions(accounts, welcomes);
    }
}
```

Each input value is one test execution, and the extension manages the corresponding mock session. Do not use static counters or shared mutable state across invocations to track mock history if tests are meant to be independent.

With parameterized tests, data from `@ValueSource` and extension-resolved parameters must all be validly resolved by Jupiter. Do not assume a `@Mock` parameter created in `@BeforeEach` will be the same instance as a parameter in `@ParameterizedTest`; use fields when you want to share a mock within the same invocation.

## 14. How Do @Nested and @TestInstance(PER_CLASS) Affect Things?

### 14.1. Nested tests

JUnit Jupiter provides `@Nested` to group scenarios:

```java
@ExtendWith(MockitoExtension.class)
class RegistrationNestedTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;

    @Nested
    class InvalidRequests {
        @Test
        void rejectsBlankEmail() {
            RegistrationService service =
                    new RegistrationService(accounts, welcomes);

            assertThrows(IllegalArgumentException.class,
                    () -> service.register(
                            new RegistrationRequest("", "PRO")));
            verifyNoInteractions(accounts, welcomes);
        }
    }
}
```

In Jupiter, an extension registered on the outer class is generally inherited within nested test contexts. Avoid registering it redundantly or creating multiple mocks with the same purpose across nesting levels unless needed.

### 14.2. PER_CLASS test instance

The default `PER_METHOD` provides strong fixture isolation. If you use:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class PerClassExampleTest {
    @Mock AccountRepository accounts;
}
```

JUnit uses **a single test class instance** across multiple test methods. `MockitoExtension` still has before/after callbacks per test, but **other fields managed by you** can retain state across tests. Do not infer that `@TestInstance(PER_CLASS)` turns a mock into a safe singleton for sharing interaction history or stubbing across tests.

When you do not need `PER_CLASS`-specific features, keeping the default `PER_METHOD` helps prevent tests from accidentally depending on execution order.

## 15. JUnit Jupiter @AfterEach and Session Teardown

JUnit executes user `@AfterEach` methods **before** `MockitoExtension`'s `AfterEachCallback`. Therefore, if you need to clean up test-owned resources (temporary files, mock servers, executors, etc.), you can place that in `@AfterEach`.

`MockitoExtension` finishes the session afterward, including enforcing strictness according to configuration. Consequently, `UnnecessaryStubbingException` can surface as a failure **after the test body has finished**; do not assume a test is green merely because every `assertEquals` in the method completed.

**There is no need to call `reset(mock)` in `@AfterEach`.** That is unnecessary with a managed lifecycle and risks wiping interaction/stubbing data before `MockitoExtension` inspects it, reducing bug-detection power.

If you use external resources such as `MockedStatic` or `MockedConstruction` in an individual test, use `try-with-resources` to close the scope per the API; do not assume `MockitoExtension` automatically closes every resource created manually by a test.

## 16. Do Not Mix MockitoExtension with Manual Initialization

Manual initialization in JUnit Jupiter, **when not using the extension**, typically looks like this:

```java
class ManualMockitoTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;

    private AutoCloseable mocks;

    @BeforeEach
    void open() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void close() throws Exception {
        mocks.close();
    }
}
```

This snippet requires importing `org.mockito.MockitoAnnotations`, `org.mockito.Mock`, `org.junit.jupiter.api.BeforeEach`, and `AfterEach`. It only illustrates **manual lifecycle management**, not a complete business test.

If you are already using:

```java
@ExtendWith(MockitoExtension.class)
class MyServiceTest {
    @Mock AccountRepository accounts;
}
```

then **do not add `MockitoAnnotations.openMocks(this)` into `@BeforeEach`**. Having two mechanisms process the annotations can unexpectedly re-create or re-inject mocks or cause confusion during cleanup and strictness evaluation.

Also do not call `MockitoAnnotations.initMocks(this)` from legacy guides when using `MockitoExtension`. Older project documentation may still use that API, but the extension is the consistent approach for JUnit Jupiter.

## 17. JUnit 4 vs. JUnit Jupiter

| JUnit 4 | JUnit Jupiter (JUnit 5) |
| --- | --- |
| `org.junit.Test` | `org.junit.jupiter.api.Test` |
| `@Before` | `@BeforeEach` |
| `@After` | `@AfterEach` |
| `@RunWith(MockitoJUnitRunner.class)` | `@ExtendWith(MockitoExtension.class)` |
| `@Rule MockitoRule` (if using rules) | Jupiter extension model |
| Runner allows only one primary choice via `@RunWith` | Multiple extensions can be composed via Jupiter's mechanism |

Jupiter example:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutTest {
    @Test
    void works() {
        // Arrange -> Act -> Assert.
    }
}
```

If migrating an older project, verify **annotation imports** and the **test engine**. Keeping the JUnit Vintage dependency around to run JUnit 4 tests does not turn `MockitoJUnitRunner` into a Jupiter extension. Each test must use the corresponding model properly.

## 18. Common Errors and Troubleshooting Guide

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `@Mock` field is `null` in `@BeforeEach` | Missing `@ExtendWith(MockitoExtension.class)` or test not run via Jupiter properly | Check imports, dependencies, test engine, and registration |
| `NullPointerException` when constructing SUT | Missing dependency in constructor or `@InjectMocks` failed to wire | Prefer explicit constructor injection |
| `UnnecessaryStubbingException` | Stub in `@BeforeEach` unused by test | Move stub to the specific test; use lenient only when justified |
| `PotentialStubbingProblem` | Stubbing matches method but actual arguments differ | Inspect wanted/actual arguments; check for bugs and contract |
| Test reports parameter mock not resolved | Missing `@Mock` on parameter or extension not registered | Ensure annotation is in the right place and `MockitoExtension` supports resolution |
| Same mock type, but `verify` sees no calls | SUT uses field mock while test verifies a separate parameter mock | Use the **same instance** via field/constructor |
| Spy makes real HTTP call during stubbing | `when(spy.method())` executes the real method | Use `doReturn` when appropriate; ideally mock external ports |
| `@InjectMocks` constructs SUT with missing dependency | Auto-injection does not guarantee all parameters are satisfied | Construct SUT via explicit constructor |
| Test passes alone, fails in suite | Shared mutable state, static fixture, `PER_CLASS` lifecycle, or unclosed resource | Isolate fixtures, avoid global state, close scopes |
| Assertions pass, yet test still fails | Extension detected unused stubbing after test | Read exception in teardown/afterEach output |
| JUnit does not run tests | Mixing `org.junit.Test` and Jupiter/test platform config | Use `org.junit.jupiter.api.Test` and configure `useJUnitPlatform()` |
| `MockitoExtension` combined with Spring causes confusion | Multiple object/mock creation mechanisms in the same test | Clarify whether writing a plain unit test or Spring context test; avoid mixing scopes |

Read the **root cause** and stack trace rather than immediately disabling strictness. An unused stubbing error indicates unnecessary setup in the test; an argument mismatch error can point to a bug in the parameters passed to a dependency.

## 19. Principles for Less Brittle Tests

1. **Keep the SUT real.** Do not mock the service itself and verify the method your test calls; that does not run business logic.
2. **Only mock external boundaries.** Repositories, HTTP gateways, or message clients are better candidates than DTOs/records or pure calculations.
3. **Use constructor injection.** Once mocks are provided by `MockitoExtension`, inject them explicitly in `@BeforeEach`.
4. **Stub per scenario.** Avoid dumping dozens of `when(...)` calls into shared setup; prefer minimal responses needed to enter the target branch.
5. **Assert outcomes before merely verifying interactions.** `verify(accounts).create(...)` does not guarantee the service returned the right receipt.
6. **Verify just enough.** Check amounts, recipients, and forbidden side effects; do not verify every getter or independent call order.
7. **Use mock parameters purposefully.** If a mock is needed across multiple lifecycle methods in the same test, use a field.
8. **Let the extension manage the lifecycle.** Avoid redundant `reset`/`openMocks`/`closeMocks` alongside it.
9. **Keep strictness valuable as a warning.** Fix redundant setup or wrong matchers instead of applying lenient everywhere.
10. **Do not confuse unit tests with integration tests.** `MockitoExtension` does not open a database, verify real email delivery, or ensure a Spring context boots.

These principles let you leverage JUnit Jupiter and Mockito without creating tests that break whenever the implementation changes.

## 20. Practice Exercise

Given the following interfaces and records:

```java
interface StockGateway {
    boolean hasStock(String sku, int quantity);
}

interface OrderGateway {
    String createOrder(String sku, int quantity);
}

interface OrderEvents {
    void created(String orderId);
}

record CreateOrderRequest(String sku, int quantity) {}
```

Design `CreateOrderService` using constructor injection with the three dependencies above. Rules: reject inputs missing a SKU or with a non-positive quantity; if out of stock, do not create an order and do not publish an event; if in stock, create the order and publish an event containing the returned order ID.

### Practice requirements

1. Add `@ExtendWith(MockitoExtension.class)` to the test class and declare three `@Mock` fields.
2. In `@BeforeEach`, instantiate the real `CreateOrderService`; **do not stub** any dependency there.
3. Success test: stub `hasStock("BOOK-1", 2)` to return `true` and `createOrder("BOOK-1", 2)` to return `"O-88"`; assert the result and verify the `created("O-88")` event.
4. Out-of-stock test: stub `hasStock(...)` to return `false`; assert the appropriate outcome and call `verifyNoInteractions(orderGateway, events)`.
5. Invalid-input test: use `assertThrows` and `verifyNoInteractions(...)` for all three dependencies; declare no stubs.
6. Add a `@Captor ArgumentCaptor<String>` for the order ID sent to `events.created(...)`; compare it with literal verification.
7. Write a separate test that creates mocks via **`@Mock` parameters** and constructs the SUT inside the method; explain why you should not mix them with other service mock fields.
8. Intentionally add an unused `when(...)` into `@BeforeEach`, observe `UnnecessaryStubbingException`, then fix it by moving the stub into the test that needs it.
9. Convert the invalid-input test to a `@ParameterizedTest` with `@ValueSource(strings = {"", " "})` and verify that mocks do not retain interactions across invocations.

### Self-check questions

- Does `MockitoExtension` initialize `@Mock` fields **before or after** the test's `@BeforeEach`?
- Why is `@BeforeAll` not an appropriate place to construct an SUT that relies on `@Mock` fields?
- Is a `@Mock` on a test parameter guaranteed to be the same instance as a `@Mock` field of the same type?
- Why can a syntactically valid stubbing still cause a test to fail during teardown?
- When is `@InjectMocks` suitable, and when is `new Service(dependency...)` clearer?
- Why does `MockitoExtension` not replace integration tests against a real database or mail service?

## 21. Summary

`MockitoExtension` integrates Mockito into the **JUnit Jupiter lifecycle**: it initializes Mockito fields before `@BeforeEach`, supports parameter mocks when needed, and manages the session and strictness after the test and `@AfterEach` finish. `@ExtendWith(MockitoExtension.class)` is the standard way to register the extension, rather than JUnit 4 runners or manual Mockito initialization.

Use `@Mock` for dependencies, `@Captor` for inspecting complex arguments, `@Spy` with caution, and `@InjectMocks` only when automatic injection makes the test clearer. For typical services, **explicit constructor injection in `@BeforeEach` and per-`@Test` stubbing** form a solid foundation.

Finally, a good test is not just about mocks created at the right lifecycle phase: it must **actually run business logic, assert outputs, and verify essential interactions** without locking down unimportant details. This separation of responsibilities between JUnit Jupiter, `MockitoExtension`, and the real SUT keeps tests maintainable as you refactor.
