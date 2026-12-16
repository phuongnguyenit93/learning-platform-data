# Reusing Minimal Configuration Without Obscuring Test Intent

## 1. Reuse Is for Reducing Repetition, Not Hiding Scenarios

When a module has many unit tests using the same SUT, repository mock, and email gateway mock, it is tempting to pull shared preparation into one place. If done carelessly, `@BeforeEach` can turn into a dumping ground for stubs, default fixtures, and implicit conditions that not every test actually needs.

The result is test methods that look very short yet are hard to understand:

```java
@BeforeEach
void setUp() {
    when(repository.findById("C-100"))
            .thenReturn(Optional.of(defaultCustomer));
    when(repository.findById("C-404"))
            .thenReturn(Optional.empty());
    when(repository.findById("C-INACTIVE"))
            .thenReturn(Optional.of(inactiveCustomer));
    when(flags.enabled("welcome-email")).thenReturn(true);
    when(clock.instant()).thenReturn(FIXED_TIME);
    service = new CustomerWelcomeService(repository, sender, flags, clock);
}
```

A test that only checks blank input may use none of the stubs above. Under strict stubbing, that test can even fail due to redundant setup. Readers must also hunt through setup to see why a test receives certain data.

**Goal of this lesson:** reuse stable, repetitive parts—such as factories for valid data, builders for complex objects, or helpers with behavior-revealing names—while keeping the essential parts of each scenario right inside the test method.

In the module **Practicing test doubles and Mockito to isolate dependencies in Java unit tests**, this approach makes tests readable, surfaces stubbing mistakes well, and reduces coupling to internal details during refactoring.

## 2. Three Things to Distinguish: Fixture, Mock, and Stubbing

| Element | What does it create or describe? | Example |
| --- | --- | --- |
| **Fixture / test data** | Valid domain data that a test uses as input or expected | An active `Customer` |
| **Mock** | A fake collaborator for the SUT to interact with | `@Mock CustomerRepository repository` |
| **Stubbing** | Response behavior of a mock for a specific call | `when(repository.findById("C-100")).thenReturn(...)` |

A factory creating `Customer` does not need to know Mockito. Conversely, a `givenCustomerExists(customer)` helper can use Mockito to configure the repository. Keeping these two responsibilities separate allows fixtures to be reused across plain tests, service tests, or other tests without dragging along mock state.

### 2.1. Fixture Factory / Object Mother

A fixture factory (sometimes called an *Object Mother*) supplies sample objects that already satisfy domain invariants. Factory names should highlight important state:

- `anActiveCustomer()` — a customer eligible to receive emails.
- `anInactiveCustomer()` — a customer who must not receive emails.
- `aCustomer(id, email, active)` — when full data must be specified.

These names convey intent far better than `createDefault()` or `getCustomer1()`.

### 2.2. Given-Named Stubbing Helpers

A helper such as `givenCustomerExists(customer)` can encapsulate a repeated stubbing line. Its name must make clear **it configures mock behavior**, not merely constructs an object:

```java
private void givenCustomerExists(Customer customer) {
    when(repository.findById(customer.id()))
            .thenReturn(Optional.of(customer));
}
```

If a test has a special stub or needs to emphasize arguments, writing `when(...)` directly inside the test can be clearer. There is no need to wrap every Mockito line in a helper just to save a few characters.

## 3. A Simple Rule for `@BeforeEach`

With Mockito and JUnit Jupiter, shared setup should typically only:

1. Instantiate the SUT with the mocks created for the current test run.
2. Create immutable supporting objects genuinely shared across every test.
3. Set up default fixtures only when **every test** requires that exact behavior and defaulting does not obscure scenario details.

Example:

```java
@ExtendWith(MockitoExtension.class)
class CustomerWelcomeServiceTest {
    @Mock CustomerRepository repository;
    @Mock WelcomeEmailSender sender;

    private CustomerWelcomeService service;

    @BeforeEach
    void setUp() {
        service = new CustomerWelcomeService(repository, sender);
    }
}
```

`@BeforeEach` does not stub the repository or sender. Therefore, each test explicitly describes the indirect inputs it requires.

With JUnit Jupiter's default `PER_METHOD`, each test run gets a fresh test instance; MockitoExtension manages mocks per test lifecycle. If a project switches to `@TestInstance(PER_CLASS)`, review mutable fields and shared state because the test instance is reused.

## 4. Java Example: Welcome Email Service

We use a small scenario to illustrate reusing fixtures while keeping test intent clear.

Assumed rules:

- `customerId` must be non-null and non-blank.
- If the repository does not find the customer, return `false` and send no email.
- If the customer is inactive, return `false` and send no email.
- If the customer is active, send an email to the right address and return `true`.
- Errors from the repository or email gateway are not silently swallowed in this example.

### 4.1. Domain Object

Place `Customer.java` in `src/main/java/com/example/customer/`:

```java
package com.example.customer;

public record Customer(String id, String email, boolean active) {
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

### 4.2. Collaborator Interfaces

`CustomerRepository.java`:

```java
package com.example.customer;

import java.util.Optional;

public interface CustomerRepository {
    Optional<Customer> findById(String customerId);
}
```

`WelcomeEmailSender.java`:

```java
package com.example.customer;

public interface WelcomeEmailSender {
    void sendWelcome(String email);
}
```

Both interfaces form the service's dependency boundary. Unit tests need no database or SMTP server; Mockito supplies repository responses and lets us verify the email is sent to the right address.

### 4.3. SUT Running Real Logic

`CustomerWelcomeService.java`:

```java
package com.example.customer;

import java.util.Objects;
import java.util.Optional;

public final class CustomerWelcomeService {
    private final CustomerRepository repository;
    private final WelcomeEmailSender sender;

    public CustomerWelcomeService(
            CustomerRepository repository,
            WelcomeEmailSender sender) {
        this.repository = Objects.requireNonNull(repository);
        this.sender = Objects.requireNonNull(sender);
    }

    public boolean sendWelcome(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }

        Optional<Customer> customer = repository.findById(customerId);
        if (customer.isEmpty() || !customer.get().active()) {
            return false;
        }

        sender.sendWelcome(customer.get().email());
        return true;
    }
}
```

The service knows nothing about Mockito. It only uses interfaces and enforces business rules.

## 5. Creating Reusable Fixtures with Meaningful Data

Create `CustomerFixtures.java` in `src/test/java/com/example/customer/`:

```java
package com.example.customer;

final class CustomerFixtures {
    private CustomerFixtures() {}

    static Customer anActiveCustomer() {
        return aCustomer("C-100", "lan@example.test", true);
    }

    static Customer anInactiveCustomer() {
        return aCustomer("C-200", "minh@example.test", false);
    }

    static Customer aCustomer(
            String id, String email, boolean active) {
        return new Customer(id, email, active);
    }
}
```

The factory returns a fresh object on every call. Default data is valid and method names clearly state key properties. If a test needs a different address, it can call `aCustomer(...)` with specific data without modifying a shared fixture.

### 5.1. Why Not Share a Single Mutable Object?

Do not hold a mutable `static Customer` and mutate its email or `active` flag between tests. If one test mutates that object, another test can receive altered data, especially when JUnit runs in parallel.

With an immutable record as in the example, each factory call creates an independent object. If a domain object is complex and mutable, the factory should still return a fresh instance or fresh builder per test.

### 5.2. When Is a Test Data Builder Needed?

For an object with only three fields, a small factory suffices. When an object has many fields, nested objects, and complex invariants, a Test Data Builder lets each test override only relevant fields:

```java
Customer customer = CustomerBuilder.aCustomer()
        .withId("C-300")
        .withEmail("hoa@example.test")
        .inactive()
        .build();
```

This illustrates builder usage; if adopted, the builder should be implemented in test sources and produce valid objects in `build()`. Do not introduce a heavy builder framework for simple objects just to construct a record.

## 6. Reusing Stubs Without Hiding Arrange

Place `CustomerWelcomeServiceTest.java` in `src/test/java/com/example/customer/`:

```java
package com.example.customer;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class CustomerWelcomeServiceTest {
    @Mock CustomerRepository repository;
    @Mock WelcomeEmailSender sender;

    private CustomerWelcomeService service;

    @BeforeEach
    void setUp() {
        // Shared setup only constructs SUT, does not stub scenarios.
        service = new CustomerWelcomeService(repository, sender);
    }

    private void givenCustomerExists(Customer customer) {
        when(repository.findById(customer.id()))
                .thenReturn(Optional.of(customer));
    }

    @Test
    void sendsEmailToActiveCustomer() {
        Customer customer = CustomerFixtures.anActiveCustomer();
        givenCustomerExists(customer);

        boolean sent = service.sendWelcome(customer.id());

        assertTrue(sent);
        verify(sender).sendWelcome("lan@example.test");
    }

    @Test
    void doesNotSendEmailToInactiveCustomer() {
        Customer customer = CustomerFixtures.anInactiveCustomer();
        givenCustomerExists(customer);

        boolean sent = service.sendWelcome(customer.id());

        assertFalse(sent);
        verifyNoInteractions(sender);
    }

    @Test
    void doesNotSendEmailWhenCustomerIsMissing() {
        when(repository.findById("C-404"))
                .thenReturn(Optional.empty());

        boolean sent = service.sendWelcome("C-404");

        assertFalse(sent);
        verifyNoInteractions(sender);
    }

    @Test
    void rejectsBlankIdBeforeCallingCollaborators() {
        assertThrows(IllegalArgumentException.class,
                () -> service.sendWelcome(" "));

        verifyNoInteractions(repository, sender);
    }
}
```

Each test reads cleanly in Given–When–Then structure:

- **Given:** create the fixture and configure the exact stub the scenario needs.
- **When:** invoke one SUT method.
- **Then:** assert the outcome and verify only important interactions.

The `givenCustomerExists(...)` helper merely factors out one repeated stubbing line. Reading `givenCustomerExists(customer)` still tells the reader the repository is configured to return that customer. The `doesNotSendEmailWhenCustomerIsMissing()` test keeps its `Optional.empty()` stub right inside the method because that specific behavior deserves emphasis.

`@MockitoSettings(strictness = Strictness.STRICT_STUBS)` makes the goal of detecting unused stubs and mismatches explicit. MockitoExtension manages the mock session; the test does not need `MockitoAnnotations.openMocks(...)` or an extra `MockitoSession`.

## 7. What to Reuse vs. What to Keep Inside the Test

| Safe to reuse | Better kept right inside the test |
| --- | --- |
| Factories creating valid entities with clear state names | Scenario-specific response stubbing |
| Builders for objects with many fields | Expected values that define assertion meaning |
| SUT construction helpers if multiple test classes genuinely share construction rules | Act and primary assertions |
| Given-named helpers describing a simple, repeated stub | Unusual argument matchers or stubbings needing explanation |
| Shared domain-meaningful constants | Boundary values specific to one test |
| Immutable sample-data helper functions | `verify(...)` expressing the scenario's interaction contract |

A practical rule of thumb: **if you have to open three helpers to understand a five-line test, reuse has gone too far**. A test should read like a brief specification of behavior, not like a configuration program requiring multi-layer tracing.

### 7.1. Good Helpers Have Behavior-Expressing Names

```java
givenCustomerExists(customer);
givenCustomerDoesNotExist("C-404");
givenCustomerIsInactive(customer);
```

Names such as `setup1()`, `prepare()`, or `doMock()` fail to state what state is configured. If a helper configures multiple collaborators, split by meaningful behavior rather than creating one generic helper.

### 7.2. Do Not Hide Expected Values in Fixtures

Avoid writing:

```java
assertEquals(CustomerFixtures.expectedWelcomeResult(),
        service.sendWelcome(customer.id()));
```

if `expectedWelcomeResult()` merely returns `true` or `false`. Expected values should appear directly in assertions (`assertTrue(...)`, `assertFalse(...)`) so readers immediately see what the test protects.

## 8. Why Not Stub Everything in `@BeforeEach`?

Suppose every test receives these stubs:

```java
@BeforeEach
void setUp() {
    service = new CustomerWelcomeService(repository, sender);
    when(repository.findById("C-100"))
            .thenReturn(Optional.of(CustomerFixtures.anActiveCustomer()));
    when(repository.findById("C-404"))
            .thenReturn(Optional.empty());
}
```

A test checking a blank ID never calls the repository. Both stubs above go unused. Under strict stubbing, Mockito can report `UnnecessaryStubbingException` at test end. Switching to `LENIENT` just to make all tests green masks redundant configuration.

Better approach:

```java
@BeforeEach
void setUp() {
    service = new CustomerWelcomeService(repository, sender);
}

@Test
void sendsEmailToActiveCustomer() {
    Customer customer = CustomerFixtures.anActiveCustomer();
    givenCustomerExists(customer);
    // Act and assert...
}
```

Stubs are created only when the test needs them. This makes indirect inputs transparent and lets strict stubbing catch when a test accidentally takes the wrong branch.

## 9. Anti-Patterns That Make Test Configuration Hard to Maintain

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| A `@BeforeEach` stubbing every business branch | Unused stubs, tests do not self-describe Given | Instantiate SUT only in setup; stub per test |
| One shared mutable default fixture | Changes in one test leak to another | Factories returning new objects or immutable objects |
| Helper named `prepare()` doing many things | Hides stubbing, fixtures, and side effects | Split helpers by clearly named behavior |
| Giant builder for a three-field object | More helper code than domain object | Use a factory or constructor directly |
| Fixture containing business logic | Expected and SUT can repeat the same bug | Fixtures only create data; expected values stay independent |
| `reset(mock)` between tests | Hides lifecycle issues and wipes stubbing/interactions unexpectedly | Fresh mocks per test instance/lifecycle |
| Using `lenient()` by default | Ignores useful unused-stub and mismatch diagnostics | Keep strict stubbing; fix setup |
| Shared static mock | Invocations/stubbing can leak between tests, conflict in parallel | `@Mock` per test or create new mocks |
| `verifyNoMoreInteractions()` in every test | Locks tests to incidental calls outside the contract | Verify only important interactions |
| Helper doing both Act and Assert | Hard to tell which line failed the test | Helpers only Arrange; keep Act/Assert in the test |
| One test verifying too many states | Hard to pinpoint failures and causes overlapping edits | Split by behavior; use parameterized tests when structure is identical |

### 9.1. `reset()` Is Not a Default Cleanup Tool

Mockito mocks created freshly per test lifecycle automatically isolate invocation history and stubbing between tests. There is no need to call:

```java
reset(repository, sender);
```

to "clean up" after each test. If you need to reset between Act and Assert, either the test actually needs to verify a different interaction or a fixture is shared too broadly. Consider splitting the test or creating fresh collaborators instead of clearing state in hard-to-follow ways.

### 9.2. `lenient()` Is Only for Justified Exceptions

`lenient().when(...)` can be valid in intentional shared setups where not every scenario exercises that stub. However, if every test uses lenient, unused-stub and mismatch diagnostics lose their value.

Before marking something lenient, check:

1. Is this stub genuinely needed in this test?
2. Can the stub be moved into the exact test method?
3. Are overly broad matchers hiding wrong arguments?
4. Is the test checking an implementation detail no longer part of the contract?

## 10. Reusing Across Scenarios: When to Use `@ParameterizedTest`?

If several cases share the exact same Given–When–Then structure and vary only in data, parameterized tests reduce duplication while preserving clarity:

```java
@ParameterizedTest
@CsvSource({
        "C-100, true",
        "C-200, false"
})
void resultMatchesCustomerStatus(String customerId, boolean active) {
    Customer customer = CustomerFixtures.aCustomer(
            customerId, customerId + "@example.test", active);
    givenCustomerExists(customer);

    assertEquals(active, service.sendWelcome(customerId));
}
```

This illustrative snippet sits inside `CustomerWelcomeServiceTest` from Section 6 and requires importing JUnit's `ParameterizedTest`/`CsvSource`. To verify whether email was sent or not, `if (active)` could branch verification; however, when two branches have distinct assertions, two individually named tests are often easier to read.

Do not convert every test into a parameterized test just to reduce method count. Use it when rows genuinely verify **the same rule** with varying data.

## 11. Small but Important Design Decisions

### 11.1. Should Fixtures Contain Mocks?

Usually no. `CustomerFixtures` should create real domain objects—not instantiate `CustomerRepository`, call `when(...)`, or hold `Mockito.mock(...)`. That keeps fixtures framework-independent and reusable across other tests.

### 11.2. Should You Create a BaseTest Class for the Entire Module?

Only when multiple test classes genuinely share a stable lifecycle or setup rule. A base class packed with mock fields and implicit stubbings forces every test class to depend on unseen details. A small fixture factory or helper composition is usually clearer than test class inheritance.

### 11.3. Should You Use `@InjectMocks`?

`@InjectMocks` is convenient for simple SUTs, but explicit constructor injection in `@BeforeEach` has the advantage that readers see precisely which dependencies are passed in:

```java
service = new CustomerWelcomeService(repository, sender);
```

There is no need to use `@InjectMocks` simply because Mockito supports it. For SUTs with multiple dependencies or multiple constructors, explicit construction also catches constructor changes immediately at compile time.

### 11.4. Default Data Should Be Valid

Factories such as `anActiveCustomer()` should return domain-valid data. When testing validation, construct invalid data **deliberately** inside that test. Avoid having default factories return objects missing an email so every test must patch multiple fields; that bloats Arrange and obscures intent.

## 12. Workflow for Applying to Existing Tests

1. **Read repetitive tests:** Identify what is domain data, what is a mock, and what is a stub.
2. **Extract pure fixtures:** Move valid object creation into test-source factories/builders without tying them to Mockito.
3. **Shrink shared setup:** Keep mock/SUT initialization and immutable configuration genuinely needed by every test.
4. **Move stubs to scenarios:** Each test declares the indirect responses it needs.
5. **Name helpers with Given:** Helpers only wrap one repeated operation with a name stating exact behavior.
6. **Keep expected values visible:** Expected values and key assertions appear directly in the test.
7. **Enable strict stubbing:** Use unused-stub/mismatch feedback to catch bad setup.
8. **Evaluate abstraction depth:** If you must trace through multiple helper layers to understand a test, bring part of Arrange back into the test method.
9. **Verify independence:** Tests run individually and together in the suite must produce identical results regardless of execution order.

## 13. Practice Exercises

1. **Shrink `@BeforeEach`:** Create a test class with three stubs in shared setup. Move stubs into the exact tests needing them and explain why validation tests no longer have unused stubs.
2. **Create a fixture factory:** Write `CustomerFixtures.anActiveCustomer()` and `anInactiveCustomer()`. Ensure every call returns a new object.
3. **Name helpers well:** Replace `prepare()` with `givenCustomerExists(customer)`. Point out what a reader learns directly from the new name.
4. **Keep expected in the test:** Remove a boolean-returning `expectedResult()` from fixtures; use `assertTrue` or `assertFalse` directly inside the test.
5. **Test strict stubbing:** Intentionally create an unused stub and observe `UnnecessaryStubbingException`. Fix by deleting the extra stub rather than switching the whole class to lenient.
6. **Compare factory vs. builder:** Create a three-field record with a factory and a multi-field entity with a builder. Explain why a builder is unnecessary for both.
7. **Spot shared state:** Create a static mutable fixture, mutate it in one test, and observe another test being affected. Switch to a factory returning separate objects.
8. **Reduce over-verification:** Remove `verifyNoMoreInteractions(...)` where it does not reflect the contract, keeping outcome assertions and verifying email sent to the right address.

### Self-Assessment Checklist

- [ ] I distinguish fixture data, mocks, and stubbing.
- [ ] Fixture factories only create domain objects, without configuring Mockito.
- [ ] `@BeforeEach` primarily initializes the SUT and mocks.
- [ ] Scenario stubs live in the test method or clearly named Given helpers.
- [ ] Factories/builders return fresh objects with valid default data.
- [ ] I do not use shared static mocks or mutable fixtures.
- [ ] I do not use `reset()` or `lenient()` to hide bad setup.
- [ ] Expected values and primary assertions are clearly visible in the test.
- [ ] I only verify contract-meaningful interactions.
- [ ] Helpers reduce duplication without forcing readers through multiple layers to understand a test.

**Takeaway:** Good reuse shortens repetitive boilerplate while preserving each test's story. Use fixture factories/builders for domain data, keep `@BeforeEach` to initializing mocks and the SUT, place stubbing per scenario, and name helpers after Given behavior. When readers can immediately see the data, mock responses, action, and outcome right inside the test method, the configuration is minimal enough without obscuring intent.