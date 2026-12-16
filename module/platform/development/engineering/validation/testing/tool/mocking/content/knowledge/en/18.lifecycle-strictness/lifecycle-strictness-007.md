# `MockitoSession` When Manual Lifecycle Management Is Needed

## 1. Why does Mockito need a clear lifecycle?

In Java unit tests, we often mock a repository, HTTP client, or email gateway to **isolate dependencies** of the object under test (*system under test* — SUT). Those mocks must be prepared before running the test; afterward, Mockito may also check stub usage and clean up internal mocking-session state.

In projects using JUnit Jupiter, the usual approach is attaching `@ExtendWith(MockitoExtension.class)`. The extension initializes `@Mock`, `@Captor`, and `@Spy` fields and manages strict stubbing per test. Yet there are cases where we **cannot or do not want to use the extension**:

- A custom test framework without built-in Mockito integration.
- A test harness that controls its own setup, execution, and teardown phases.
- Tests invoked by a special runner that does not use JUnit callbacks.
- A test-support class that needs to decide when to start/finish a session and which `Strictness` level applies.

In those cases, `MockitoSession` is the tool for **manually managing the Mockito lifecycle and stub usage checks** without wiring annotations manually or skipping strictness enforcement.

Lesson objectives in the **Lifecycle and Strictness** chapter:

1. Know how to create and finish a `MockitoSession` properly.
2. Understand the roles of `initMocks(...)`, `startMocking()`, and `finishMocking()`.
3. Distinguish `STRICT_STUBS`, `WARN`, and `LENIENT`; understand why a test can fail at teardown.
4. Use JUnit Jupiter or a manual test harness to manage sessions **per test**, preventing leaks.
5. Use sessions only when justified; avoid turning mock management into over-verification of interactions.

Examples use Java 17, JUnit Jupiter, and Mockito 5.x. For other Mockito versions, verify the API and configured strictness in your project.

## 2. What does `MockitoSession` do — and what does it not do?

A session bundles three responsibilities:

| Phase | API | Meaning |
| --- | --- | --- |
| **Start** | `Mockito.mockitoSession().initMocks(this).strictness(...).startMocking()` | Initializes Mockito annotations and opens a configured session |
| **Execute** | SUT runs; test uses `when(...)`, `assertEquals(...)`, `verify(...)` | Tests behavior; Mockito records invocations and stubbings |
| **Finish** | `session.finishMocking()` | Ends the session, cleans up, and runs relevant strictness checks |

`MockitoSession` **does not**:

- Call SUT methods on its own.
- Deduce the expected result of a business rule.
- Replace `assertEquals`, `assertThrows`, or `verify(...)` where those assertions are needed.
- Automatically close separate scopes of `MockedStatic` or `MockedConstruction`.
- Turn a test without assertions into a test with business value.

It manages **mock lifecycle and usage rules**, not a full test runner.

### 2.1. Minimal syntax

```java
import org.mockito.Mockito;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

MockitoSession session = Mockito.mockitoSession()
        .initMocks(this)
        .strictness(Strictness.STRICT_STUBS)
        .startMocking();

try {
    // Prepare stubs, run SUT, and assert.
} finally {
    session.finishMocking();
}
```

Here `this` is the test instance holding Mockito-annotated fields. If there are no annotations to initialize, a session can still manage strictness for mocks created within its scope, though you should do so only when the session adds real value.

**Note:** `MockitoSession` is not a resource used directly with `try (session)` like a standard `AutoCloseable`. The management mechanism provided by this API is calling `finishMocking()`. Use `finally` or a teardown callback guaranteed to execute.

### 2.2. Lifecycle diagram

```mermaid
flowchart TD
    A["Create test instance"] --> B["startMocking: open session, init @Mock"]
    B --> C["Arrange: stub per scenario"]
    C --> D["Act: run real SUT"]
    D --> E["Assert: check output and side effects"]
    E --> F["finishMocking: check strict stubs and close session"]
    F --> G["Next test: fresh session and mocks"]
```

If a test fails during Act or Assert, closing the session must still happen. If a session is left open, later test runs on the same thread may be affected and unused-stub detection becomes unreliable.

## 3. When to use the extension, a session, or plain annotation initialization?

| Option | Who drives the lifecycle? | When preferred? |
| --- | --- | --- |
| `@ExtendWith(MockitoExtension.class)` | JUnit Jupiter + Mockito | **Default** for ordinary JUnit 5 unit tests |
| `MockitoSession` | Test or framework calls start/finish directly | When integrating Mockito into a custom test lifecycle |
| `MockitoAnnotations.openMocks(this)` | Test opens and closes the `AutoCloseable` itself | When mainly needing annotation initialization and managing the rest manually |
| `Mockito.mock(SomePort.class)` | Test code creates mocks manually | When there are only a few mocks and no annotations or dedicated session are needed |

`openMocks(this)` mainly handles annotation initialization and returns a closeable resource; it is **not an equivalent substitute** for `MockitoSession`'s strict stubbing management.

Do not mix `MockitoExtension`, `openMocks(this)`, and `MockitoSession.initMocks(this)` on the same set of `@Mock` fields: overlapping mechanisms can reinitialize mocks or tangle lifecycles, making tests hard to follow. Choose **one lifecycle owner** per test.

## 4. Business example: sending a welcome email

Suppose a registration service must satisfy these hypothetical requirements:

- `userId` must be non-`null` and non-blank.
- The service looks up the email via `UserDirectory`, which is a dependency to stub in unit tests.
- If the user is found, send exactly one email with template `welcome-v1` and return `true`.
- If not found, return `false` and **do not send an email**.
- If the ID is invalid, throw `IllegalArgumentException` before calling dependencies.

In the example, `WelcomeService` is the SUT running real code. `UserDirectory` and `WelcomeSender` are collaborators; Mockito controls lookup data and observes email sending.

### 4.1. Dependency interfaces

Place each `public` declaration in its own Java file of the same name under `src/main/java/com/example/welcome/`:

```java
// UserDirectory.java
package com.example.welcome;

import java.util.Optional;

public interface UserDirectory {
    Optional<String> findEmail(String userId);
}
```

```java
// WelcomeSender.java
package com.example.welcome;

public interface WelcomeSender {
    void send(String email, String templateCode);
}
```

### 4.2. Business class

```java
// WelcomeService.java
package com.example.welcome;

import java.util.Objects;
import java.util.Optional;

public final class WelcomeService {
    private final UserDirectory directory;
    private final WelcomeSender sender;

    public WelcomeService(UserDirectory directory, WelcomeSender sender) {
        this.directory = Objects.requireNonNull(directory, "directory");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    public boolean sendWelcome(String userId) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }

        Optional<String> email = directory.findEmail(userId);
        if (email.isEmpty()) {
            return false;
        }

        sender.send(email.get(), "welcome-v1");
        return true;
    }
}
```

This is a small class using dependency injection. Using `MockitoSession` in the tests below is for **learning how to manage Mockito manually**, not to imply production code should use or know about sessions.

## 5. JUnit Jupiter test manually opening and closing `MockitoSession`

Place `src/test/java/com/example/welcome/WelcomeServiceSessionTest.java`:

```java
package com.example.welcome;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.Mockito;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class WelcomeServiceSessionTest {
    @Mock UserDirectory directory;
    @Mock WelcomeSender sender;

    private MockitoSession session;
    private WelcomeService service;

    @BeforeEach
    void setUp() {
        // Each test starts with a fresh session.
        session = Mockito.mockitoSession()
                .initMocks(this)
                .strictness(Strictness.STRICT_STUBS)
                .startMocking();

        // @Mock fields are already initialized by Mockito here.
        service = new WelcomeService(directory, sender);
    }

    @AfterEach
    void tearDown() {
        if (session != null) {
            session.finishMocking();
            session = null;
        }
    }

    @Test
    void sendsWelcomeEmailWhenUserExists() {
        // Arrange: stub only for this scenario.
        when(directory.findEmail("U-42"))
                .thenReturn(Optional.of("lan@example.test"));

        // Act: run the real SUT.
        boolean result = service.sendWelcome("U-42");

        // Assert: result and important side effect.
        assertTrue(result);
        verify(sender).send("lan@example.test", "welcome-v1");
    }

    @Test
    void doesNotSendWhenUserIsUnknown() {
        when(directory.findEmail("U-99"))
                .thenReturn(Optional.empty());

        assertFalse(service.sendWelcome("U-99"));
        verifyNoInteractions(sender);
    }

    @Test
    void rejectsBlankUserIdWithoutCallingDependencies() {
        // No stubs: the validation branch needs no indirect data.
        assertThrows(IllegalArgumentException.class,
                () -> service.sendWelcome(" "));

        verifyNoInteractions(directory, sender);
    }
}
```

This test class **does not attach `@ExtendWith(MockitoExtension.class)`**. Mockito is initialized via `MockitoSession` in `@BeforeEach` and finalized in `@AfterEach`.

With JUnit Jupiter's default lifecycle, each test method gets a fresh test class instance. Even so, the vital rule remains **each test run must have its own session that gets closed**; never hold a session in a static field or reuse it across tests.

### 5.1. What happens at each stage?

| Moment | What actually happens |
| --- | --- |
| `@BeforeEach` | `startMocking()` initializes `directory` and `sender` and enables strictness for the session |
| `when(...)` in test | Declares simulated repository response; SUT has not run yet |
| `service.sendWelcome(...)` | SUT runs real logic and calls collaborators as needed |
| `assertTrue/False`, `verify(...)` | Verifies business behavior occurred |
| `@AfterEach` | `finishMocking()` checks stubbing misuse per strictness and closes the session |

You do not need `verify(directory).findEmail("U-42")` solely because there is a matching `when(...)`. In the happy-path scenario, what matters to check is **the email went to the right recipient with the right template**; how many times the repository is read should only be verified if required by the contract.

## 6. When is strictness checked?

`STRICT_STUBS` helps uncover "green" tests that still have flawed Mockito configuration. Two characteristic cases:

- **Unused stubbing:** a stub is declared, yet no invocation uses it. For example, a validation test never reaches the repository, yet setup still has `when(directory.findEmail("U-42")).thenReturn(...)`.
- **Stubbing argument mismatch:** one set of arguments is stubbed, yet the SUT calls the same method with different arguments. In matching situations, strict stubbing can catch this early with `PotentialStubbingProblem`.

With a session, some mock-usage errors can appear **right when the SUT runs**, whereas unused-stub checks normally occur when `finishMocking()` is called. Hence a test can execute past every assertion in the test method and still **fail at teardown**.

### 6.1. Unused-stub example

The following snippet is designed to **fail when strict stubbing checks run**:

```java
@Test
void exampleWithUnusedStub() {
    when(directory.findEmail("U-42"))
            .thenReturn(Optional.of("lan@example.test"));

    // Blank userId: SUT rejects before calling directory.
    assertThrows(IllegalArgumentException.class,
            () -> service.sendWelcome(" "));
}
```

`assertThrows` may pass, yet `finishMocking()` in `@AfterEach` notices `findEmail("U-42")` went unused and can report `UnnecessaryStubbingException`. The fix is to **drop the excess stub**, not relax the whole session.

### 6.2. Why shouldn't all stubs go into `@BeforeEach`?

```java
@BeforeEach
void setUp() {
    // ... startMocking(), create service ...
    when(directory.findEmail("U-42"))
            .thenReturn(Optional.of("lan@example.test"));
}
```

In `rejectsBlankUserIdWithoutCallingDependencies()`, the SUT does not query the repository. If a shared stub is declared in `@BeforeEach` yet goes unused, `STRICT_STUBS` mode can report an unnecessary stub.

**Good practice:** initialize mocks and the SUT in setup, while **stubbing individually in each test** according to the data that scenario actually needs. This keeps Given–When–Then visible to readers and avoids hidden setup.

## 7. Comparing the three `Strictness` modes

| Mode | Meaning | Typical outcome |
| --- | --- | --- |
| `Strictness.STRICT_STUBS` | Detects unused stubs and mismatches; reduces verification duplication | Tests can fail early or at teardown when stub configuration has issues |
| `Strictness.WARN` | Reports warnings/hints for stubbing issues without the same strict failure level | Tests can pass while emitting warnings that must be read |
| `Strictness.LENIENT` | Does not apply the strict stubbing checks above | Fewer warnings, yet easily overlooks unused stubs or mismatches |

For new unit tests, **prefer `STRICT_STUBS`**. `WARN` can assist when upgrading a legacy test suite; `LENIENT` should be used only with a concrete reason and narrow scope.

### 7.1. Setting strictness when starting a session

```java
MockitoSession session = Mockito.mockitoSession()
        .initMocks(this)
        .strictness(Strictness.STRICT_STUBS)
        .startMocking();
```

Specifying the mode explicitly avoids depending on defaults of a version or initialization mechanism. If a test harness needs to adjust strictness across phases, `MockitoSession` also provides `setStrictness(...)`, though that is a special case; never switch strictness mid-test just to "rescue" a failing assertion.

### 7.2. Is `lenient()` a fix for every error?

No. Example:

```java
lenient().when(directory.findEmail("U-42"))
        .thenReturn(Optional.of("lan@example.test"));
```

This syntax marks **one specific stubbing** as lenient, requiring `import org.mockito.Mockito.lenient`. It occasionally fits when setup is intentionally shared across branches while not every test uses it.

However, before using `lenient()`, ask yourself:

1. Does this stub need to exist in this test?
2. Can the stub be moved from `@BeforeEach` into the test that actually uses it?
3. Are matchers too broad or different from the data passed by the SUT?
4. Is the test coupled to unnecessary implementation details?

Fixing wrong data or deleting excess stubs is usually better than switching the whole session to `LENIENT`.

## 8. Managing a session within a single test method without callbacks

If a test harness has no `@BeforeEach`/`@AfterEach`, you can actively open and close a session within the same method. The following is **another standalone test class**, without `MockitoExtension` and without Section 5's setup:

```java
package com.example.welcome;

import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.Mockito;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ManuallyScopedSessionTest {
    @Mock UserDirectory directory;
    @Mock WelcomeSender sender;

    @Test
    void startsAndFinishesSessionInOneMethod() {
        MockitoSession session = Mockito.mockitoSession()
                .initMocks(this)
                .strictness(Strictness.STRICT_STUBS)
                .startMocking();

        try {
            WelcomeService service = new WelcomeService(directory, sender);
            when(directory.findEmail("U-42"))
                    .thenReturn(Optional.of("lan@example.test"));

            assertTrue(service.sendWelcome("U-42"));
            verify(sender).send("lan@example.test", "welcome-v1");
        } finally {
            // Even if an assertion or SUT code throws, the session must finish.
            session.finishMocking();
        }
    }
}
```

This snippet illustrates the rule **one session has one open point and one close point**. For standard JUnit Jupiter tests, the `MockitoExtension` version is much shorter and preferred.

### 8.1. When a test already failed: `finishMocking(Throwable)`

`MockitoSession` provides the `finishMocking(Throwable failure)` overload. When you already know the test failed, passing that failure lets the session clean up while avoiding a competing strict-stubbing report obscuring the primary failure. Typical usage is **frameworks/harnesses managing lifecycle manually**, where the runner knows the test error.

Illustrative pattern for a test method or runner allowed to throw `Throwable`:

```java
MockitoSession session = Mockito.mockitoSession()
        .initMocks(this)
        .strictness(Strictness.STRICT_STUBS)
        .startMocking();
Throwable testFailure = null;

try {
    runScenario(); // Runner executes SUT and assertions.
} catch (Throwable failure) {
    testFailure = failure;
    throw failure;
} finally {
    session.finishMocking(testFailure);
}
```

This is **pseudocode for runner integration**, not a standalone code block: `runScenario()` is supplied by the framework/test harness and the enclosing method must declare/permit `throws Throwable`. If you do not need runner-level failure reporting control, `finishMocking()` in teardown is simpler.

**Do not skip `finishMocking(...)` on error.** Leaving a session open just because a test failed pollutes the mocking lifecycle and can mask errors in subsequent tests.

## 9. Do not confuse strict stubbing with interaction verification

In `STRICT_STUBS` mode, Mockito treats invocations that used a matching stub as verified for `verifyNoMoreInteractions(...)` purposes. That reduces the need to write `verify(...)` on every call solely to "clear" interactions from the unverified list.

Yet keep them distinct:

- **Stub used:** shows a call matching a stubbing rule was executed.
- **Correct business result:** must be proved by assertions on return values, exceptions, or side effects.
- **Required interactions:** when the contract demands emailing the right user or sending nothing on error, use `verify(...)` or `verifyNoInteractions(...)` appropriately.

Example:

```java
when(directory.findEmail("U-42"))
        .thenReturn(Optional.of("lan@example.test"));

boolean result = service.sendWelcome("U-42");
assertTrue(result);
verify(sender).send("lan@example.test", "welcome-v1");
```

There is no need to add `verify(directory).findEmail("U-42")` if the directory lookup count is not a requirement. Conversely, **strict stubs do not automatically check that `sender.send(...)` went to the right recipient** — asserting this side effect remains valuable.

## 10. Managing objects, threads, and other resources properly

### 10.1. Do not share sessions across tests

Avoid:

```java
static MockitoSession sharedSession; // Should not be used.
```

A session spanning multiple tests makes it hard to tell which stub is unused or which test created it, and risks collisions when the runner executes in parallel. A session should belong to one test or one independent test execution coordinated by a harness.

Avoid opening a new session on the same thread while an old session has not yet finished. Leaving a prior session open can lead to lifecycle errors when the next session starts.

### 10.2. Watch out for mocks created before the session

If code creates mocks before `startMocking()` or reuses mocks across tests, the test harness struggles to ensure every invocation and stubbing is tracked by the right session. The safe pattern is **initializing mocks/annotations after starting the session**, then instantiating the SUT with those exact mocks.

In the JUnit example:

```java
session = Mockito.mockitoSession().initMocks(this)
        .strictness(Strictness.STRICT_STUBS)
        .startMocking();
service = new WelcomeService(directory, sender);
```

### 10.3. Sessions do not replace static and construction mocking scopes

`MockedStatic<T>` and `MockedConstruction<T>` have their own scopes and must be closed properly, usually via `try-with-resources`:

```java
try (MockedStatic<SomeUtility> utilities =
        Mockito.mockStatic(SomeUtility.class)) {
    // Stub and use static methods within scope.
}
```

This is an **illustrative snippet** assuming a `SomeUtility` class; `import org.mockito.MockedStatic` is required if used. Finishing `MockitoSession` is no excuse to skip closing these scopes. Use static/construction mocking only when truly needed, as they couple tests to implementation details.

### 10.4. Concurrency and differing lifecycles

Do not use a shared mock/session instance where parallel tests arbitrarily alter stubbing. For tasks running on background threads, establish an explicit synchronization and teardown strategy; a session opened and closed on the main thread does not by itself guarantee all background work has completed.

When a framework has its own lifecycle management, keep ownership boundaries clear: **whoever opens the session is responsible for closing it**, even on failure.

## 11. Reading errors and handling by root cause

| Symptom | Possible cause | Appropriate action |
| --- | --- | --- |
| `@Mock` is still `null` | `startMocking()` not called or `initMocks(this)` not run on the right test instance | Open session before creating SUT |
| Test passes Act yet fails in `@AfterEach` | `finishMocking()` detected an unused stub | Move stub to the right test or delete excess stub |
| `PotentialStubbingProblem` | Likely stubbed argument A while SUT passed B | Check argument matchers, IDs, and business flow |
| `UnnecessaryStubbingException` | Declared a response that was never used | Remove stub; do not switch whole suite to lenient |
| Mocks unexpectedly reinitialized | Mixing extension, `openMocks`, and session | Pick one lifecycle owner |
| Next test hits lifecycle error | Previous session was never closed | Use `finally` or teardown callback |
| Test fails under parallel runs | Session/mock sharing state across tests | Create fresh mocks per test; no static sessions |
| Test green despite sending wrong email | Only stubbed repository without asserting side effect | `verify(sender)` with right email/template |
| Noisy errors after test already failed | Runner closed session without knowing root failure | Consider `finishMocking(testFailure)` at runner layer |
| Overuse of `LENIENT` | Hides excess stubs or mismatches | Prefer `STRICT_STUBS` and fix setup |

## 12. Workflow for choosing and managing a session

1. **Pick the simplest tool that suffices:** standard JUnit Jupiter tests use `MockitoExtension`; special test harnesses use `MockitoSession`.
2. **Identify who owns the lifecycle:** each test/runner execution has one place calling `startMocking()` and one place calling `finishMocking()`.
3. **Initialize mocks:** use `initMocks(testInstance)` for `@Mock`, `@Captor`, and `@Spy` as needed.
4. **Set strictness explicitly:** start with `STRICT_STUBS` to catch bad setup.
5. **Stub only the data the scenario needs:** avoid mechanical shared stubbing.
6. **Run the SUT and assert per contract:** check outputs, exceptions, or key interactions; do not merely verify Mockito threw no errors.
7. **Close the session even on failure:** use teardown/finally; harnesses knowing the root failure can use the `finishMocking(Throwable)` overload.
8. **Read strictness messages:** fix unused stubs and mismatched arguments before considering `lenient()`.

## 13. Practice exercises

**Exercise A — Session cycle.** Write a JUnit Jupiter test having `@Mock UserDirectory` and `@Mock WelcomeSender` **without using `MockitoExtension`**. Initialize mocks with `MockitoSession` in `@BeforeEach`, finish in `@AfterEach`, and verify the email goes to the right recipient.

**Exercise B — Unused stub.** Put `when(directory.findEmail("U-42")).thenReturn(...)` into shared setup, then run the `sendWelcome(" ")` test. Predict why `assertThrows` passes while the test can still fail when `finishMocking()` runs. Move the stub into the test that needs it and re-verify.

**Exercise C — Detecting wrong user ID.** Stub `findEmail("U-42")` yet change Act to `sendWelcome("U-43")`. Explain why the mock does not return expected data and why strict stubbing can report a mismatch; fix with contract-aligned input/stub instead of unconditional `anyString()`.

**Exercise D — Self-managed within one method.** Write a test with `try/finally` calling `finishMocking()`. Intentionally fail an assertion and confirm the session-closing method still executes.

**Exercise E — Tool selection.** Given three cases: an ordinary JUnit Jupiter test; a custom-built test framework; a unit test with a single manually mocked interface. Explain whether to use `MockitoExtension`, `MockitoSession`, or `mock(...)`, and why.

**Exercise F — Avoiding over-verification.** In the successful email-send scenario, keep `assertTrue(result)` and `verify(sender).send("lan@example.test", "welcome-v1")`. Explain why `verify(directory, times(1))` is unnecessary if lookup count is not part of the contract.

### Checklist before completing

- [ ] I know how to create a session with `Mockito.mockitoSession()` and call `startMocking()`.
- [ ] I initialize `@Mock` via `initMocks(this)` before creating the SUT.
- [ ] I finish the session with `finishMocking()` even when a test fails.
- [ ] I do not mix `MockitoExtension`, `openMocks`, and `MockitoSession` for the same mocks.
- [ ] I understand `STRICT_STUBS` can detect issues at teardown.
- [ ] I stub only the calls needed for each scenario.
- [ ] I do not use `LENIENT` to mask bad setup.
- [ ] I do not reuse one session arbitrarily across tests or threads.
- [ ] I still assert business behavior rather than relying solely on strictness.

**Key takeaway:** `MockitoSession` is useful when you need **explicit control over mock lifecycle and strictness** outside standard extension mechanisms. Open the session before using annotations/mocks, run the real SUT and verify the contract, and **always call `finishMocking()`** to close the session and catch problematic stubbing setups. For ordinary JUnit Jupiter tests, `MockitoExtension` remains simpler; add manual sessions only when integration requirements genuinely demand it.
