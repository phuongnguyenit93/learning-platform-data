# Initializing `@Mock` with `MockitoExtension`

## 1. Why Let JUnit 5 Initialize Mocks?

In Java unit tests, the class under test often depends on a repository, HTTP client, notification gateway, or other services. To test that class's decisions in isolation, we can replace its collaborators with **mocks** created by Mockito. A mock can return pre-configured data (*stubbing*) and record invocations so tests can verify interactions (*verification*).

There are two components that are easy to confuse at first:

- **`@Mock`** is a Mockito annotation marking a field or parameter that should be provided with a mock.
- **`@ExtendWith(MockitoExtension.class)`** is a JUnit Jupiter (JUnit 5) annotation registering Mockito's extension to create and manage annotated mocks within the test lifecycle.

Simply writing `@Mock` on a field **does not automatically give that field a value**. In JUnit 5 tests, `MockitoExtension` is the standard way to initialize mock fields before each test and integrate Mockito checks after the test runs.

The goal of this lesson in the **Mock Creation** chapter is to distinguish three roles: **the real object under test**, **simulated collaborators**, and **the extension responsible for initializing mocks**. From this foundation, subsequent lessons can expand to argument matchers, `verify`, and `ArgumentCaptor` without making tests overly coupled to implementation details.

## 2. Preparing JUnit Jupiter and Mockito

The examples use **Java 17**, **JUnit Jupiter 5**, and **Mockito 5**. In a real project, use the versions managed in your build or dependency catalog; the versions below are **pinned examples**, not implying the latest release.

For Maven, add the test dependencies:

~~~xml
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
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.2</version>
        </plugin>
    </plugins>
</build>
~~~

These are the relevant sections to place in a valid Maven project `pom.xml`; there is no need to create an extra `<build>` section if the file already has one. The `mockito-junit-jupiter` library brings in the Mockito components needed for normal usage, so you do not need to declare `mockito-core` a second time just to run the example. A compatible Maven Surefire version executes JUnit Jupiter; with other build tools, configure the corresponding test runner.

If the project uses Gradle Groovy DSL, the corresponding declaration is:

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Place the test class under `src/test/java`. Import `@Test` from `org.junit.jupiter.api.Test` and `@ExtendWith` from `org.junit.jupiter.api.extension.ExtendWith`; do not mix JUnit 4 runner mechanisms into JUnit 5 examples.

## 3. Complete Example: MockitoExtension Initializing Two Mocks

Suppose we need to test user registration rules:

1. Before creating an account, check whether the email already exists.
2. If it does not exist, save the user and send a welcome message.
3. If it already exists, reject the registration and do not save or send a notification.

**`RegistrationService` is the real class**. `UserRepository` and `WelcomeNotifier` are ports replaced by mocks, because this test cares about the service's rules and does not need a database or an email system.

Create `src/test/java/demo/RegistrationServiceTest.java` with self-contained content:

~~~java
package demo;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {

    // Dependency ports of the class under test.
    interface UserRepository {
        boolean existsByEmail(String email);
        User save(User user);
    }

    interface WelcomeNotifier {
        void sendWelcome(String email);
    }

    record User(String email) {}

    // Real object containing the rules to verify.
    static class RegistrationService {
        private final UserRepository repository;
        private final WelcomeNotifier notifier;

        RegistrationService(UserRepository repository,
                            WelcomeNotifier notifier) {
            this.repository = repository;
            this.notifier = notifier;
        }

        User register(String email) {
            if (repository.existsByEmail(email)) {
                throw new IllegalArgumentException("Email đã tồn tại");
            }

            User saved = repository.save(new User(email));
            notifier.sendWelcome(saved.email());
            return saved;
        }
    }

    @Mock
    UserRepository repository;

    @Mock
    WelcomeNotifier notifier;

    RegistrationService service;

    @BeforeEach
    void setUp() {
        // MockitoExtension has already initialized the two @Mock fields.
        service = new RegistrationService(repository, notifier);
    }

    @Test
    void register_whenEmailIsNew_savesAndSendsWelcome() {
        // Arrange: two controlled assumptions about the repository.
        when(repository.existsByEmail("lan@example.com"))
            .thenReturn(false);
        when(repository.save(any(User.class)))
            .thenAnswer(invocation -> invocation.getArgument(0));

        // Act: run the real service's logic.
        User result = service.register("lan@example.com");

        // Assert: confirm the result and business effects.
        assertEquals("lan@example.com", result.email());
        verify(repository).save(new User("lan@example.com"));
        verify(notifier).sendWelcome("lan@example.com");
    }

    @Test
    void register_whenEmailExists_doesNotSaveOrNotify() {
        when(repository.existsByEmail("lan@example.com"))
            .thenReturn(true);

        assertThrows(IllegalArgumentException.class,
            () -> service.register("lan@example.com"));

        verify(repository, never()).save(any(User.class));
        verifyNoInteractions(notifier);
    }
}
~~~

The example uses `record`, requiring Java 16 or higher (Java 17 is used in the configuration section). Since `User` is a record, it compares by component values; thus `verify(repository).save(new User("lan@example.com"))` matches the object created inside the service. For older Java versions, replace the record with a regular class and implement `equals/hashCode` if you still want value-based object comparison.

The success test uses `thenAnswer(...)` so `save` returns the user passed in. That is a **way to construct data for the unit test**, not proof that a real database saves and returns the record that way. The failure test only stubs the duplicate email branch; we do not stub `save` or the notifier because this path does not call those methods.

### How to Run

In the directory containing `pom.xml`:

~~~powershell
mvn -Dtest=RegistrationServiceTest test
~~~

Or with Gradle Wrapper on Windows:

~~~powershell
.\gradlew.bat test --tests demo.RegistrationServiceTest
~~~

When configured correctly, the test runner should report **2 tests run, 0 failures, 0 errors**. This is the expected output for the example code; this lesson does not require running a build of the current repository.

## 4. When Does MockitoExtension Initialize Mocks?

By default, JUnit Jupiter creates **a new instance of the test class for each `@Test` method**. With `MockitoExtension`, the general sequence for each test is:

~~~text
JUnit 5 creates RegistrationServiceTest instance
           |
           v
MockitoExtension processes @Mock and provides mocks
           |
           v
JUnit runs @BeforeEach -> creates real RegistrationService
           |
           v
JUnit runs @Test -> stub, act, assert, verify
           |
           v
MockitoExtension validates/completes Mockito session
~~~

Therefore, inside `@BeforeEach`, `repository` and `notifier` are already initialized; we can pass them through the service's constructor. Each independent `@Test` method has its own mocks and stubbing data under the default lifecycle, without needing `reset(...)` before or after the test.

If you want to verify directly when first learning, you can add:

~~~java
assertNotNull(repository);
assertNotNull(notifier);
~~~

to `setUp()` (along with importing `org.junit.jupiter.api.Assertions.assertNotNull`). However, once a test already uses the mocks successfully, those assertions just repeat what the extension already did.

## 5. Initializing Mocks on Fields vs. Parameters

`MockitoExtension` also supports providing mocks via **parameters** annotated with `@Mock`, such as in a test method:

~~~java
interface ClockPort {
    int currentHour();
}

@Test
void createsMockForParameter(@Mock ClockPort clock) {
    when(clock.currentHour()).thenReturn(9);

    assertEquals(9, clock.currentHour());
    verify(clock).currentHour();
}
~~~

This snippet is placed **inside a test class registered with `@ExtendWith(MockitoExtension.class)`**, with `ClockPort` being an interface used in the test. Parameter injection is suitable when a mock is only needed for a specific scenario.

| Style | Easily observable scope | When to use |
| --- | --- | --- |
| `@Mock UserRepository repository;` | Field of the test instance; accessible to `@BeforeEach` and test methods. | Multiple tests share the same kind of dependencies to build the real object. |
| `void test(@Mock ClockPort clock)` | Parameter of the method itself, supplied with a mock by JUnit/Mockito. | A mock is only needed in one test or a callback declaring that parameter. |

If you simultaneously declare `@Mock` on a **field** and on a **parameter** of the same type, do not assume they are **the same single mock**. Make sure to use the exact instance passed into the object under test and use that same instance in stubbing/verification.

## 6. Is `@InjectMocks` Required?

No. The main example **explicitly calls the constructor**:

~~~java
service = new RegistrationService(repository, notifier);
~~~

This approach makes dependency relationships explicit. When you want Mockito to automatically figure out how to instantiate the object and pass mocks in, you can use `@InjectMocks`:

~~~java
@Mock UserRepository repository;
@Mock WelcomeNotifier notifier;

@InjectMocks RegistrationService service;
~~~

In this abbreviated example, you need to import `org.mockito.InjectMocks` and place the field in a test class with `MockitoExtension`. `@InjectMocks` attempts to instantiate/inject dependencies via constructor, setter, or field depending on the class design; this is a **test initialization helper**, not a dependency injection container like Spring.

`@InjectMocks` does not guarantee all dependencies are injected if the object's structure is unsuitable. When a test hits a `NullPointerException` or needs special setup, inspect the constructor and injection options; you can prefer constructing the real object manually as in the previous section. Never put `@Mock` on **the service under test itself**, because then its business methods will not actually execute.

## 7. How Does It Differ from `Mockito.mock(...)` and `openMocks(...)`?

| Initialization approach | Mechanism | Notes |
| --- | --- | --- |
| `@ExtendWith(MockitoExtension.class)` + `@Mock` | Extension creates mocks in the JUnit Jupiter lifecycle and manages the Mockito session. | Standard choice for JUnit 5 unit tests. |
| `UserRepository repository = mock(UserRepository.class);` | Creates a mock directly using the Mockito API. | Suitable when only a local mock is needed or code does not run under JUnit. |
| `MockitoAnnotations.openMocks(this)` | Initializes annotated fields manually; returns `AutoCloseable`. | If used manually, the resource must be closed according to the lifecycle; no need to combine with the extension. |

Example of a local mock without annotations:

~~~java
UserRepository repository = mock(UserRepository.class);
when(repository.existsByEmail("lan@example.com")).thenReturn(true);
~~~

With this approach, you must import `org.mockito.Mockito.mock` (or use a static import). When already using `MockitoExtension` to process `@Mock`, **do not simultaneously call `openMocks(this)` or reinitialize the field with `mock(...)`**. Having multiple mock instances easily causes bugs: you stub one object while the service uses another.

## 8. Strict Stubbing and Common Errors

With `MockitoExtension`, Mockito typically runs at the **`STRICT_STUBS`** level by default. This mode helps detect some unused stubbings and mismatched arguments. For example:

~~~java
// Wrong for the intent if the test does not call existsByEmail:
when(repository.existsByEmail("khac@example.com"))
    .thenReturn(true);
~~~

If a stub is not used in the scenario, the test may fail with `UnnecessaryStubbingException` at the end. The proper fix is usually to **remove the unused stub**, or fix the test input so the stub reflects the scenario being tested. Do not broadly add `lenient()` to hide errors.

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `@Mock` field is `null` in `@BeforeEach` | Forgot to register `MockitoExtension`, wrong annotation/import, or running with another runner. | Check `@ExtendWith(MockitoExtension.class)`, JUnit Jupiter imports, and the `mockito-junit-jupiter` dependency. |
| `UnnecessaryStubbingException` | Test sets up a stub that is never called; too much shared setup. | Only stub data actually used; consider removing stubbing from `@BeforeEach`. |
| `PotentialStubbingProblem` or stubbing mismatch | Real code calls the mock with arguments different from the stub's assumption. | Check passed data; fix expectations or source code per the contract. |
| `Wanted but not invoked` | `verify` tracks the wrong instance, wrong arguments, or the branch did not call the dependency. | Check which mock the service holds, conditional branches, and arguments. |
| `NullPointerException` after a mock call | Method is unstubbed; a reference return type can get the default `null`. | Stub essential results; do not expect a mock to run real logic on its own. |
| `No tests found` | Test naming, `@Test`, or test runner misconfigured. | Check `org.junit.jupiter.api.Test`, Surefire/Gradle JUnit Platform configuration, and `src/test/java`. |
| Mockito/Byte Buddy error creating mock | Incompatible runtime/JDK or instrumentation mechanism blocked. | Read the stack trace and check JVM–Mockito compatibility; configure the agent per environment instructions. |

**Mock default values** do not represent the real contract: an unstubbed method returning `boolean` usually returns `false`; an unstubbed method returning an object may return `null`, an empty value, or another default depending on the type/configuration. When data determines business branches, stub explicitly and state your assumptions.

## 9. Principles for Using `@Mock` to Keep Tests Refactor-Resilient

- **Inject dependencies via explicit constructors:** pass mocks into the real object under test; avoid initializing the same dependency in multiple ways.
- **Stub per scenario:** the new-email test only needs data for the success path; the duplicate-email test does not need stubs for saving the user or sending a notification.
- **Prefer checking observable outcomes:** use assertions for return values, exceptions, or state. Add `verify(...)` if the call/effect itself is a business requirement.
- **Do not verify every internal call:** `verifyNoMoreInteractions(...)` and order checks are only useful when extra interactions are forbidden or call order is a contract.
- **Keep integration tests for real wiring:** mocking the repository/email sender helps test the service, but does not prove database mappings, email protocols, transactions, or HTTP work properly.

### Mini Practice Exercises

1. Change the email in the tests to `"minh@example.com"` and update stubbing, assertions, and verification. The tests must pass when using the same value consistently across boundaries.
2. In the duplicate-email test, temporarily change `verifyNoInteractions(notifier)` to `verify(notifier).sendWelcome("lan@example.com")`. The test must fail because the service rightly does not send an email on the error branch; restore the original check.
3. Try removing `@ExtendWith(MockitoExtension.class)` and observe the error when `@Mock` fields are not initialized. Then restore the annotation and rerun.

**Remember:** with JUnit Jupiter, pairing `@ExtendWith(MockitoExtension.class)` and `@Mock` initializes mocks in alignment with the test lifecycle. Create the **real service**, inject **mock dependencies**, stub minimally, and verify meaningful behavior. Only when you need to inspect interactions or passed data more deeply should you choose the appropriate argument matchers, `verify`, and `ArgumentCaptor`.