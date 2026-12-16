# WantedButNotInvoked: Expected Call Did Not Happen

## 1. Understanding the Error Message Correctly

When writing Java unit tests with Mockito, we can require:

```java
verify(emailGateway).send(
        new WelcomeEmail("lan@example.test", "WELCOME_V1"));
```

This statement **does not send an email**. It asks Mockito to confirm that the corresponding call was executed on the right mock. If Mockito cannot find a matching invocation, the test fails.

A typical message:

```text
org.mockito.exceptions.verification.WantedButNotInvoked:
Wanted but not invoked:
emailGateway.send(
    WelcomeEmail[recipient=lan@example.test, templateCode=WELCOME_V1]
);
Actually, there were zero interactions with this mock.
```

This is an **illustrative message**; display details depend on the Mockito version and argument types. The core meaning is: **the call required by verification is not present among the recorded invocations on the inspected mock**.

Do not rush to add a stubbing, change `times(1)` to `times(0)`, or delete `verify(...)` just to make the test green. First, you need to know **whether, according to the business contract, that call actually had to occur**.

The lesson **"WantedButNotInvoked: Expected Call Did Not Happen"** belongs to the **Troubleshooting** chapter, in the module on practicing test doubles and Mockito to isolate dependencies in Java unit tests. The content goes from how to read the message, to practical JUnit Jupiter examples, to techniques for finding the root cause without making tests brittle during refactoring.

### Learning Objectives

- Know how Mockito checks the mock, method, arguments, invocation count, and timing.
- Distinguish **stubbing** from **verification** and understand why `when(...).thenReturn(...)` does not cause a call to happen.
- Diagnose an unexecuted SUT branch, wrong mock injection, argument mismatch, and premature verification in async code.
- Distinguish `WantedButNotInvoked` from `ArgumentsAreDifferent`, `UnnecessaryStubbingException`, and invocation count errors.
- Fix the actual production bug or test expectation error according to the contract, rather than blindly tweaking matchers.

## 2. What `verify(...)` Actually Checks

With Mockito:

```java
verify(emailGateway).send(command);
```

is by default equivalent to:

```java
verify(emailGateway, times(1)).send(command);
```

Mockito searches for a matching invocation based on these elements:

| Element | What must be satisfied? | Example |
| --- | --- | --- |
| **Instance** | The exact mock that the SUT used | `emailGateway`, not another mock of the same interface |
| **Method** | Correct method name/signature | `send(...)`, not `queue(...)` |
| **Arguments** | Actual arguments match values or matchers | Correct recipient and template |
| **Count** | Satisfies the verification mode | Default is exactly once |
| **Timing** | Invocation occurred before Mockito checked | After Act or after an async task finishes |

If the mock **received no calls at all**, Mockito typically reports *zero interactions with this mock*. If the mock received a different method or different arguments, the message may list the actual invocations or another verification error. Not all mismatches throw the exact `WantedButNotInvoked` class.

### Stubbing, Act, and Verification Differ

| Action | Role | Does it prove the SUT called the mock? |
| --- | --- | --- |
| `when(repository.findById(id)).thenReturn(data)` | Configures a simulated response if a call matches | **No** |
| `service.sendWelcome(id)` | Runs the real business logic, which may call collaborators | Not enough by itself to know which calls occurred |
| `verify(gateway).send(email)` | Checks recorded invocations | **Yes**, if verification passes |

A call processed by Mockito inside the `when(...)` syntax is for **stub declaration**, not a business invocation counted as if the SUT executed it. **A declared stub does not force the SUT to use it.**

## 3. Step-by-Step Diagnostic Workflow

```mermaid
flowchart TD
    A["verify(...) did not find the invocation"] --> B{"Is the call required by the contract?"}
    B -->|No| C["Fix test: assert outcome/no interaction"]
    B -->|Yes| D{"Did the SUT reach the branch that should call it?"}
    D -->|Not yet| E["Check data, early returns, exceptions"]
    D -->|Yes| F{"Does the SUT use the exact mock being verified?"}
    F -->|No| G["Fix wiring, dependency injection, lifecycle"]
    F -->|Yes| H{"Did the invocation occur before verify?"}
    H -->|Not yet| I["Await guaranteed async/reactive completion"]
    H -->|Yes| J{"Do method/arguments/count match?"}
    J -->|No| K["Compare Wanted and Actual"]
    J -->|Yes| L["Re-check scope/invocation history"]
```

The order above prevents jumping straight to `any()` or `lenient()`. In particular, if a test expects an interaction that the contract **forbids**, Mockito is accurately reflecting the SUT's behavior and the test itself needs to be fixed.

## 4. Self-Contained Example: Welcome Email Service

Suppose a service has these hypothetical requirements:

- `customerId` must not be `null` and must not be blank.
- Customer not found: return `false` and do not send an email.
- Customer did not opt in to welcome emails: return `false` and do not send.
- Customer opted in: send **exactly one** email with template `WELCOME_V1` and return `true`.

These rules give us both a **branch that must interact** and **branches that must not interact**, making it ideal for understanding `WantedButNotInvoked`.

### 4.1. Domain and Collaborator Interfaces

Place each `public` declaration in a file of the same name under `src/main/java/com/example/welcome/`.

`Customer.java`:

```java
package com.example.welcome;

public record Customer(
        String id, String email, boolean welcomeEmailOptIn) {
    public Customer {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("email is required");
        }
    }
}
```

`WelcomeEmail.java`:

```java
package com.example.welcome;

public record WelcomeEmail(String recipient, String templateCode) {
    public WelcomeEmail {
        if (recipient == null || recipient.isBlank()
                || templateCode == null || templateCode.isBlank()) {
            throw new IllegalArgumentException("Invalid email command");
        }
    }
}
```

`CustomerDirectory.java`:

```java
package com.example.welcome;

import java.util.Optional;

public interface CustomerDirectory {
    Optional<Customer> findById(String customerId);
}
```

`EmailGateway.java`:

```java
package com.example.welcome;

public interface EmailGateway {
    void send(WelcomeEmail command);
}
```

The Java record `WelcomeEmail` has value-based `equals/hashCode`, so in tests we can construct a new expected instance to verify without needing an `ArgumentCaptor` when we only care about the full payload.

### 4.2. Real SUT with Early `return` Branches

`WelcomeService.java`:

```java
package com.example.welcome;

import java.util.Objects;
import java.util.Optional;

public final class WelcomeService {
    private final CustomerDirectory directory;
    private final EmailGateway gateway;

    public WelcomeService(CustomerDirectory directory, EmailGateway gateway) {
        this.directory = Objects.requireNonNull(directory, "directory");
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    public boolean sendWelcome(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }

        Optional<Customer> found = directory.findById(customerId);
        if (found.isEmpty()) {
            return false;
        }

        Customer customer = found.get();
        if (!customer.welcomeEmailOptIn()) {
            return false;
        }

        gateway.send(new WelcomeEmail(
                customer.email(), "WELCOME_V1"));
        return true;
    }
}
```

`gateway.send(...)` is only called when the customer is found **and** the customer opted in to receive emails. Mockito does not alter `if` branches in the SUT to satisfy a test's expectations.

## 5. Standalone Runnable JUnit Jupiter + Mockito Test Suite

File `src/test/java/com/example/welcome/WelcomeServiceTest.java`:

```java
package com.example.welcome;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class WelcomeServiceTest {
    @Mock CustomerDirectory directory;
    @Mock EmailGateway gateway;

    private WelcomeService service;

    @BeforeEach
    void setUp() {
        // MockitoExtension already initializes @Mock fields before @BeforeEach.
        service = new WelcomeService(directory, gateway);
    }

    @Test
    void sendsEmailToCustomerWhoOptedIn() {
        when(directory.findById("U-42")).thenReturn(Optional.of(
                new Customer("U-42", "lan@example.test", true)));

        boolean sent = service.sendWelcome("U-42");

        assertTrue(sent);
        verify(gateway).send(new WelcomeEmail(
                "lan@example.test", "WELCOME_V1"));
    }

    @Test
    void doesNotSendWhenCustomerOptedOut() {
        when(directory.findById("U-99")).thenReturn(Optional.of(
                new Customer("U-99", "minh@example.test", false)));

        assertFalse(service.sendWelcome("U-99"));
        verifyNoInteractions(gateway);
    }

    @Test
    void doesNotSendWhenCustomerIsMissing() {
        when(directory.findById("U-404"))
                .thenReturn(Optional.empty());

        assertFalse(service.sendWelcome("U-404"));
        verifyNoInteractions(gateway);
    }

    @Test
    void invalidIdStopsBeforeCollaboratorCalls() {
        assertThrows(IllegalArgumentException.class,
                () -> service.sendWelcome(" "));

        verifyNoInteractions(directory, gateway);
    }
}
```

In the success branch, `verify(gateway).send(...)` is meaningful because **sending exactly one email to the right person is the contract**. In the non-sending branches, `verifyNoInteractions(gateway)` expresses the requirement accurately. There is no need to mock SMTP or start a Spring context to test the service's logic.

### 5.1. Deliberately Wrong Test Producing `WantedButNotInvoked`

The following snippet is for learning diagnostics; **do not add it as-is to a test suite that must pass**:

```java
@Test
void deliberatelyFailsByExpectingEmailForOptedOutCustomer() {
    when(directory.findById("U-99")).thenReturn(Optional.of(
            new Customer("U-99", "minh@example.test", false)));

    assertFalse(service.sendWelcome("U-99"));

    // Contractually wrong: opted-out customers must not be emailed.
    verify(gateway).send(new WelcomeEmail(
            "minh@example.test", "WELCOME_V1"));
}
```

`WelcomeService` returns `false` before the `gateway.send(...)` line; the mock gateway receives no invocation. Therefore, verification expecting an email may throw `WantedButNotInvoked`. **The bug is in the test expectation**, not in the SUT.

Fix the test to:

```java
assertFalse(service.sendWelcome("U-99"));
verifyNoInteractions(gateway);
```

If the test's intended purpose was to verify **successful sending**, change the input data to an opted-in customer and assert `true`. Never modify production code to send an email against the rules just to make `verify(...)` pass.

## 6. Cause 1: SUT Does Not Enter the Expected Branch

This is the first cause to check when the error message says **zero interactions**.

| Actual branch | Why did `send(...)` not occur? | Correct test assertion |
| --- | --- | --- |
| `customerId` blank | SUT throws exception before lookup | `assertThrows` and no interactions |
| Directory returns `Optional.empty()` | SUT executes `return false` | Do not send email |
| `welcomeEmailOptIn == false` | SUT intentionally skips email | Do not send email |
| Directory throws exception | SUT exits before `gateway.send(...)` | Exception per contract |
| SUT has altered condition or argument | Wrong branch might be a bug | Check concrete input and condition |

A good diagnostic habit is to **assert the SUT's return value before verifying**:

```java
boolean sent = service.sendWelcome("U-42");
assertTrue(sent);

verify(gateway).send(new WelcomeEmail(
        "lan@example.test", "WELCOME_V1"));
```

If `assertTrue(sent)` already fails, the problem lies in the data or business flow before reaching `send(...)`. Inspect early `return` statements instead of looking only at Mockito.

### 6.1. Unused Stubs and Default Answers

For example, forgetting to configure the repository:

```java
// Missing when(directory.findById("U-42")).
boolean sent = service.sendWelcome("U-42");
```

With Mockito's typical default answer, an unstubbed method returning `Optional<T>` may return `Optional.empty()`. The SUT sees no customer and returns `false`; hence the gateway is not called. Do not assume every unstubbed method returns `null`, as Mockito has special handling for certain types like `Optional` and collections.

Case of stubbing the wrong ID:

```java
when(directory.findById("U-41")).thenReturn(Optional.of(
        new Customer("U-41", "lan@example.test", true)));

// SUT queries a different ID than the one stubbed on the mock.
service.sendWelcome("U-42");
```

With `MockitoExtension` and strict stubbing, this argument mismatch can even be caught early as `PotentialStubbingProblem`. It is a stubbing configuration issue and **should not be solved with an overly broad `anyString()` matcher** if the exact customer ID is part of the contract.

### 6.2. Do You Need to Mock Every Dependency?

No. Only stub the calls actually needed by the branch under test. For a blank `customerId`, the service rejects it before querying the directory, so the test needs no stubbing and should verify no interactions:

```java
assertThrows(IllegalArgumentException.class,
        () -> service.sendWelcome(" "));

verifyNoInteractions(directory, gateway);
```

This avoids `UnnecessaryStubbingException` and keeps each test expressing its exact scenario.

## 7. Cause 2: Verifying the Wrong Mock Instance

Mockito records invocation history **per mock object**, not "per interface" globally across all `EmailGateway` mocks.

Deliberately wrong example:

```java
EmailGateway observedGateway = mock(EmailGateway.class);
EmailGateway actualGateway = mock(EmailGateway.class);

WelcomeService wrongWiring =
        new WelcomeService(directory, actualGateway);

when(directory.findById("U-42")).thenReturn(Optional.of(
        new Customer("U-42", "lan@example.test", true)));

wrongWiring.sendWelcome("U-42");

// Wrong: SUT uses actualGateway, but the test verifies observedGateway.
verify(observedGateway).send(new WelcomeEmail(
        "lan@example.test", "WELCOME_V1"));
```

This is an illustrative snippet inside a test that already has `directory`; it requires static import `org.mockito.Mockito.mock`. The SUT did call a mock, but **the verified mock received zero calls**, which can produce `WantedButNotInvoked`.

The fix is not switching to a broad matcher:

```java
EmailGateway gateway = mock(EmailGateway.class);
WelcomeService service = new WelcomeService(directory, gateway);

// After stubbing directory and running service:
verify(gateway).send(new WelcomeEmail(
        "lan@example.test", "WELCOME_V1"));
```

### 7.1. Checking Lifecycle and Dependency Injection

Configuration mistakes that commonly lead to verifying the wrong mock:

- The SUT is constructed **before** `@Mock` fields are initialized by `MockitoExtension` or `MockitoSession`.
- The test creates mock A, while the SUT constructor receives mock B or a real implementation.
- Using `@InjectMocks` without knowing which dependency was injected; the SUT uses a different field/constructor than expected.
- Manually calling `MockitoAnnotations.openMocks(this)` alongside `MockitoExtension`, causing confusion over lifecycle ownership.
- The test creates a standalone `@Mock`, while the SUT is managed by a Spring context using a different bean.
- With Spring, distinguish `@Mock` in unit tests from mechanisms that **override beans in the context**, such as `@MockitoBean` in supported Spring versions.
- The test uses two different spies/mocks of the same class, then verifies the wrong reference.

Prefer explicit constructor injection:

```java
@BeforeEach
void setUp() {
    service = new WelcomeService(directory, gateway);
}
```

This makes it easy to confirm which mocks the SUT is using. Do not test dependency injection by guessing from field names.

## 8. Cause 3: Actual Method or Arguments Differ from Expectation

Suppose the SUT sends:

```java
gateway.send(new WelcomeEmail(
        "lan@example.test", "WELCOME_V1"));
```

But the test verifies:

```java
verify(gateway).send(new WelcomeEmail(
        "minh@example.test", "WELCOME_V1"));
```

Here an invocation of `send(...)` did occur, but **the argument did not match**. Mockito may report `ArgumentsAreDifferent` showing *Wanted*/*Actual* sections, or another verification message depending on context. Do not see the word "wanted" and assume there were zero interactions.

Common causes:

- Wrong ID, email, template, or letter casing.
- The object's `equals/hashCode` is not implemented by value.
- Overly narrow or wrong-type matcher; for example `eq("U-42")` when the method received `"U-43"`.
- The test uses a typed matcher like `anyString()` or `any(WelcomeEmail.class)`, while the actual argument is `null`.
- The SUT normalizes or transforms the input per requirements, but the expected value does not reflect that yet.

### 8.1. Using a Broad Matcher for Diagnosis, Not to Hide Bugs

If you do not yet know whether `send(...)` ran at all, temporarily check:

```java
verify(gateway).send(any(WelcomeEmail.class));
```

Requires static import `org.mockito.ArgumentMatchers.any`. If the broad verification passes while the exact verification fails, the issue is likely the **payload**. Once you find the cause, return to the exact expected value if recipient/template is part of the contract.

### 8.2. Using `ArgumentCaptor` to Observe the Real Payload

```java
ArgumentCaptor<WelcomeEmail> captor =
        ArgumentCaptor.forClass(WelcomeEmail.class);

verify(gateway).send(captor.capture());

assertEquals("lan@example.test", captor.getValue().recipient());
assertEquals("WELCOME_V1", captor.getValue().templateCode());
```

Requires importing `org.mockito.ArgumentCaptor` and static importing `org.junit.jupiter.api.Assertions.assertEquals`. This snippet is executed **after Act**.

**Important limitation:** if there is no `send(...)` invocation, `verify(gateway).send(captor.capture())` itself still fails. A captor only extracts data from a call **that already happened**; it is not a tool for generating calls to fix `WantedButNotInvoked`.

In our example, `WelcomeEmail` is a record and therefore has value equality. When you just want to check the entire payload, `verify(gateway).send(new WelcomeEmail(...))` is usually shorter than a captor.

## 9. Cause 4: Verifying Too Early in Asynchronous Code

If the SUT sends the email on an executor, `CompletableFuture`, or a reactive pipeline, the test may reach `verify(...)` before the task actually calls the gateway:

```java
// Illustrates a DIFFERENT asynchronous API from the synchronous WelcomeService above.
CompletableFuture<Boolean> result = asyncService.sendWelcomeAsync("U-42");

// May be too early if the task has not reached gateway.send(...) yet.
verify(gateway).send(expectedEmail);
```

`asyncService`, `expectedEmail`, and the async method are variables/concepts for the illustrative scenario, not complete classes from section 4.

**Prefer awaiting completion provided by the API contract:**

```java
CompletableFuture<Boolean> result = asyncService.sendWelcomeAsync("U-42");

assertTrue(result.join());
verify(gateway).send(expectedEmail);
```

This pattern is valid **if completing the future guarantees the email-sending side effect has finished**. If the SUT launches a fire-and-forget task not chained into the future, `join()` does not synchronize the background task; the design must be fixed to expose an observable completion signal.

With Reactor, merely creating a `Mono` may not even run the pipeline:

```java
Mono<Boolean> result = reactiveService.sendWelcomeReactive("U-42");
// Cannot yet assert that gateway.send(...) has occurred.
```

You must subscribe and check signals with an appropriate tool, such as `StepVerifier`:

```java
StepVerifier.create(result)
        .expectNext(true)
        .verifyComplete();

verify(gateway).send(expectedEmail);
```

This illustrates a separate reactive SUT and requires Reactor Test. Just like with futures, publisher completion does not automatically guarantee that any fire-and-forget side effects outside the pipeline have finished.

### 9.1. `timeout(...)` Does Not Replace Proper Synchronization

```java
verify(gateway, timeout(1_000)).send(expectedEmail);
```

Requires static import `org.mockito.Mockito.timeout`. This verification waits up to a duration for a matching call to appear. It can be useful when the system does not provide a good completion signal, but:

- It only proves the **invocation**, not that the whole task has finished.
- It relies on wall-clock time and is susceptible to CI load.
- It does not verify the `onNext/onError/onComplete` signal sequence of a reactive publisher.

Avoid `Thread.sleep(...)` as a way to wait "long enough"; prefer future completion, latches with clear conditions, or `StepVerifier` when the test truly needs async execution.

## 10. Cause 5: Wrong Invocation Count or Verification Scope

| Case | Illustration | What to check |
| --- | --- | --- |
| No matching invocation | Expects `send(expected)`, mock not called | Branch, wiring, timing |
| Invocation exists, different argument | Expects `lan@example.test`, actual `minh@example.test` | Actual argument and equality |
| Expected once, actual twice | `verify(gateway).send(expected)` | Duplicate send bug or overly tight expectation? |
| Expected twice, actual once | `verify(gateway, times(2)).send(expected)` | Missing required business step? |
| Different method called | Expects `send(...)`, actual `queue(...)` | Check interface contract |
| Right method, wrong object | SUT calls gateway A, test verifies gateway B | Fix dependency wiring |

These situations can produce different errors such as `TooManyActualInvocations`, `TooFewActualInvocations`, or `ArgumentsAreDifferent`, not always `WantedButNotInvoked`. Read both **expected** and **actual interactions**, not just the exception class name.

### 10.1. When to Use `never()`, `verifyNoInteractions`, `verifyNoMoreInteractions`?

| API | What does it check? |
| --- | --- |
| `verify(gateway, never()).send(any())` | No `send` invocation matches the stated matcher |
| `verifyNoInteractions(gateway)` | Zero interactions of any kind with the gateway |
| `verifyNoMoreInteractions(gateway)` | No unverified invocations remain on the gateway, per Mockito verification semantics |

Tests for an opted-out customer can use `verifyNoInteractions(gateway)` because **sending no email at all** is a requirement. However, do not add `verifyNoMoreInteractions(...)` to every test by default: that can make tests fail needlessly during refactors that preserve business behavior.

If a test truly requires **not calling** a method, use `never()` or `verifyNoInteractions(...)` as appropriate. Do not change `times(1)` to `times(0)` just to silence an error when the real requirement mandates sending.

## 11. Reading Invocation History When the Cause Is Unclear

### 11.1. Stack Trace Reading Procedure

1. Identify the **failing test file and `verify(...)` line**.
2. Read the **Wanted** section to see which mock, method, and arguments were expected.
3. Read the **Actually** section: zero interactions at all, or other calls present?
4. Check the **Act result** and `if/return/throw` branches in the SUT.
5. Confirm the **exact mock instance** injected by the constructor or framework.
6. If async, check the completion condition instead of guessing timing.
7. Only then decide whether to fix the SUT, the expected value, or test setup.

### 11.2. Inspecting Invocations on a Mock

To aid investigation, you can print the list of calls recorded by Mockito:

```java
System.out.println(
        Mockito.mockingDetails(gateway).printInvocations());
```

Requires importing `org.mockito.Mockito`. This is a temporary debugging tip, not a default assertion; avoid logging sensitive data or cluttering CI logs unnecessarily. If there are no calls, inspect branches and wiring. If `send(...)` was called with a different email, analyze the payload instead of forcing a zero-interaction interpretation.

### 11.3. When Are Breakpoints Needed?

A useful breakpoint sequence:

- Right before `service.sendWelcome(...)` in the test.
- Early `return` statements in the service.
- The `gateway.send(...)` line in the SUT.
- The `verify(...)` line after Act.

Do not modify production code just to add side effects for a test; prefer assertions and invocation history first.

## 12. Distinguishing from Related Mockito Errors

| Error or symptom | Primary meaning | Fix |
| --- | --- | --- |
| `WantedButNotInvoked` | Expected invocation for verification not found | Check branch, object, timing, and arguments |
| `ArgumentsAreDifferent` | Call occurred but payload/argument differed from expected | Compare Wanted/Actual |
| `UnnecessaryStubbingException` | Stub unused under strictness | Remove or move stub to the test that needs it |
| `PotentialStubbingProblem` | Signs of argument mismatch between stub and actual call | Fix ID/matcher/scenario data |
| `TooManyActualInvocations` | More matching invocations than requested mode | Check duplicate calls, adjust expectation if appropriate |
| `TooFewActualInvocations` | Fewer matching invocations than requested mode | Check missing behavior or expected count |
| `NoInteractionsWanted` | Test checked for no interactions, but interactions occurred | Verify whether prohibition belongs to the contract |

**Stubbing is not verification.** Writing `when(directory.findById(...)).thenReturn(...)` when the SUT does not use it can trigger a strict stubbing error. Conversely, verifying the gateway when no call occurred is a verification issue. One test can contain both bugs, and whichever fails first depends on execution flow.

## 13. Fix by Root Cause Rather Than Making Tests Green at All Costs

### 13.1. Test Is Right, SUT Is Wrong

If the contract requires sending an email to an opted-in customer and the SUT skips the call due to a wrong condition, fix the SUT and keep the assertion:

```java
assertTrue(service.sendWelcome("U-42"));
verify(gateway).send(new WelcomeEmail(
        "lan@example.test", "WELCOME_V1"));
```

The test is catching a meaningful regression.

### 13.2. SUT Is Right, Test Is Wrong

An opted-out customer must not receive an email:

```java
assertFalse(service.sendWelcome("U-99"));
verifyNoInteractions(gateway);
```

Fix the **expectation**, do not relax business rules just so Mockito turns green.

### 13.3. Wrong Wiring

Pass the same mock that the test stubs and verifies into the SUT. In Spring tests, use the bean-overriding mechanism appropriate for your framework version if a Spring context is needed. For regular unit tests, manual constructor injection is clearer and faster.

### 13.4. Verification at the Wrong Time

Await `CompletableFuture` completion if it represents the full observable behavior; with Reactor, use a subscriber/`StepVerifier`. Do not add arbitrary delays in the SUT.

### 13.5. Verification Outside the Contract

If a test only needs to know the return value is correct, it does not necessarily need to verify every cache/repository call. Only verify interactions that are genuine requirements, such as "send exactly one email" or "do not send an email when the customer has not opted in". Tests will be far less affected by internal implementation changes.

## 14. Diagnostic Exercises

1. **Reading messages:** `verify(gateway).send(expected)` fails and the log reports *zero interactions*. Name the first three groups of causes to check and why.
2. **Wrong branch expectation:** Create a customer with `welcomeEmailOptIn=false`, call the SUT, then verify email sending. Explain `WantedButNotInvoked` and fix the test.
3. **Missing stub:** Remove `when(directory.findById("U-42"))` in the successful send test. Explain the SUT result and why the gateway was not called.
4. **Wrong mock:** Create two `EmailGateway` mocks, inject mock A, verify mock B. Fix the setup using explicit constructor injection.
5. **Wrong payload:** The SUT sends `lan@example.test`, the test expects `minh@example.test`. Use `ArgumentCaptor` to inspect the actual call, then determine whether the bug is in code or the test per requirements.
6. **Duplicate send:** The SUT calls `send(...)` twice while the test uses `verify(gateway).send(command)`. Contrast the outcome with the zero-calls case.
7. **Async:** Suppose the API returns `CompletableFuture<Boolean>`. Compare verifying immediately after calling with verifying after `join()`; state the condition for `join()` to guarantee correct timing.
8. **Strict stubs:** Stub the repository for a different ID than the SUT requests. Distinguish `PotentialStubbingProblem` from `WantedButNotInvoked`.
9. **Avoid over-verifying:** Remove `verifyNoMoreInteractions(...)` that does not reflect the contract, keeping outcome assertions and important send/no-send verifications.

### Self-Assessment Checklist

- [ ] I know `verify(mock).method(...)` defaults to expecting exactly one invocation.
- [ ] I understand `thenReturn(...)` does not itself generate a business invocation.
- [ ] I read both the **Wanted** and **Actual** parts of the Mockito message.
- [ ] I check early `return/throw` branches before modifying matchers.
- [ ] I confirm the SUT was injected with the exact mock object being verified.
- [ ] I distinguish having zero invocations from an argument mismatch.
- [ ] I only use `ArgumentCaptor` for calls that actually occurred.
- [ ] I await proper completion in async tests rather than relying on `Thread.sleep`.
- [ ] I distinguish `never()`, `verifyNoInteractions`, and `verifyNoMoreInteractions`.
- [ ] I only verify interactions that belong to the business contract.

**Key takeaway:** `WantedButNotInvoked` states that **the expected call was not found by Mockito on the verified mock**. Diagnose in order: **does the contract require the call → did the SUT enter that branch → is it the right mock → did the invocation happen in time → do method, arguments, and count match**. Fixing the true root cause helps unit tests catch real bugs without becoming fragile during refactoring.
