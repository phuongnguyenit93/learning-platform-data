# Distinguishing Unstubbed Behavior from Explicitly Stubbing `null`

## 1. Two ways to produce the same result, with different meanings in unit tests

With Mockito, when you create `mock(...)` and **do not configure a call**, Mockito still has to return a value matching the method's return type. That value is determined by the mock's *default answer*. Under the standard default configuration (`RETURNS_DEFAULTS`), a method returning a business object such as `Customer` normally receives `null`.

Conversely, when you write `when(repository.findById("C-1")).thenReturn(null)`, you are **explicitly declaring a response** for a matching invocation. In this specific case, the result received by the code under test (SUT) may also be `null`, yet the test's meaning and the effect of the stubbing mechanism differ.

```java
CustomerRepository repository = mock(CustomerRepository.class);

// Unstubbed: Mockito uses the default answer.
Customer a = repository.findById("C-1"); // Normally null.

// Explicitly stub a business scenario: customer C-1 does not exist.
when(repository.findById("C-1")).thenReturn(null);
Customer b = repository.findById("C-1"); // null due to declared stub.
```

In this example, `CustomerRepository` is an interface with `Customer findById(String id)` and `Customer` is a business data type. **You cannot look at `a` and `b` in isolation to tell which came from a stub.** To understand the difference, you must examine how the mock was configured, the invocation parameters, and the method's contract.

## 2. Mockito's default return mechanism

A mock created with `mock(CustomerRepository.class)` normally uses the default answer `Answers.RETURNS_DEFAULTS`, unless you change the configuration with `withSettings().defaultAnswer(...)` or another setup mechanism.

In modern Mockito, common responses when **no matching stubbing exists** are:

| Method return type | Typical default value | Easy-to-misread point |
| --- | --- | --- |
| `Customer`, a business object | `null` | Test may enter the "not found" branch even if you forgot to stub |
| `boolean` / `Boolean` | `false` | Does not mean the real system answered "does not exist" |
| `int`, `long`, and primitive numeric types | `0` or `0L` respectively | Can mask missing stock or quantity setup bugs |
| `List<Customer>`, `Set<Customer>`, and common collections | Empty collection | Do not assume omitting a stub produces `null` |
| `Optional<Customer>` | `Optional.empty()` | Very different from a stub intentionally returning `null` for `Optional` |
| `void` | Does nothing | Does not mean sending email or writing to the database actually happened |

This is **test double behavior**, not a rule of the real system. A mock configured with `RETURNS_SMART_NULLS`, `RETURNS_DEEP_STUBS`, or a custom `Answer` may respond differently. Therefore, do not build a test's business meaning solely on Mockito implicitly returning a convenient value.

### Response selection diagram

```mermaid
flowchart TD
    A[SUT calls method on mock] --> B{Is there a matching stubbing?}
    B -->|Yes| C[Answer via thenReturn / thenThrow / Answer]
    B -->|No| D[Apply the mock's default answer]
    C --> E[SUT processes result]
    D --> E
```

**Key point:** `thenReturn(null)` is a configuration for a specific call; declaring nothing leaves Mockito to look up a default answer based on the return type and mock settings.

## 3. Self-contained Java example: customer lookup

Suppose a service displays a customer's name. The **legacy** repository contract is that `findById(id)` returns `null` when absent. In newer designs, `Optional<Customer>` usually expresses the not-found state more clearly; we will revisit that option later.

The example uses Java 17, JUnit Jupiter, and Mockito. Each `public` declaration is placed in a `.java` file of the same name under package `com.example.customer`.

### 3.1. Model and repository

```java
// Customer.java
package com.example.customer;

public record Customer(String id, String name) {}
```

```java
// CustomerRepository.java
package com.example.customer;

import java.util.List;
import java.util.Optional;

public interface CustomerRepository {
    // Example contract: return null when the customer is not found.
    Customer findById(String id);

    // Additional methods to observe other default answers.
    List<Customer> findActive();
    Optional<Customer> findOptionalById(String id);
    long countActive();
    boolean existsById(String id);
}
```

### 3.2. SUT: `CustomerDisplayService`

```java
// CustomerDisplayService.java
package com.example.customer;

import java.util.Objects;

public final class CustomerDisplayService {
    private final CustomerRepository repository;

    public CustomerDisplayService(CustomerRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public String displayName(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }

        Customer customer = repository.findById(customerId);
        return customer == null ? "Khách chưa xác định" : customer.name();
    }
}
```

The business class only needs the `CustomerRepository` interface, so unit tests can inject a mock via constructor and test the logic without accessing a database.

## 4. Direct comparison of two JUnit tests

Suppose `@ExtendWith(MockitoExtension.class)` is used to initialize the `@Mock` field. In this example, both the **unconfigured** test and the test **configured to return `null`** can pass the assertion on the fallback string:

```java
// CustomerDisplayServiceTest.java
package com.example.customer;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CustomerDisplayServiceTest {
    @Mock CustomerRepository repository;

    @Test
    void noStubCanAccidentallyPassMissingCustomerScenario() {
        CustomerDisplayService service = new CustomerDisplayService(repository);

        // No data arranged for findById("C-1").
        assertEquals("Khách chưa xác định", service.displayName("C-1"));
    }

    @Test
    void explicitNullDocumentsMissingCustomerScenario() {
        when(repository.findById("C-1")).thenReturn(null);
        CustomerDisplayService service = new CustomerDisplayService(repository);

        assertEquals("Khách chưa xác định", service.displayName("C-1"));
    }

    @Test
    void existingCustomerUsesStubbedValue() {
        when(repository.findById("C-1"))
                .thenReturn(new Customer("C-1", "Lan"));
        CustomerDisplayService service = new CustomerDisplayService(repository);

        assertEquals("Lan", service.displayName("C-1"));
    }
}
```

Read the test names and the **Arrange** sections:

- `noStubCanAccidentallyPassMissingCustomerScenario` is shown as a **warning case**. The assertion succeeds because the mock defaults to `null`; a test author can accidentally omit test data and still see green.
- `explicitNullDocumentsMissingCustomerScenario` explicitly states the scenario **customer C-1 is absent** under the repository contract. That is intentional indirect input.
- `existingCustomerUsesStubbedValue` shows the opposite case: if stubbing is missing, it receives `null`, returns the fallback string, and fails instead of displaying the customer's name.

**Regarding runtime output:** Under `RETURNS_DEFAULTS`, if the same `findById("C-1")` invocation returns `null` in both cases, the SUT receives no signal telling it whether `null` was a default or explicitly configured. Mockito records the mock invocation in both cases. The difference lies in how the test sets up the scenario and in stubbing management.

## 5. `thenReturn(null)` only applies when the invocation matches

A stub can be bound to concrete arguments:

```java
CustomerRepository repository = org.mockito.Mockito.mock(CustomerRepository.class);
org.mockito.Mockito.when(repository.findById("C-1")).thenReturn(null);

Customer first = repository.findById("C-1");  // From stub: null.
Customer second = repository.findById("C-2"); // No matching stub: default null.
```

In the snippet above, both calls return `null`, yet they have **different response sources**. The call for `"C-2"` remains unconfigured. Do not infer that a single `thenReturn(null)` statement applies to every `id` value.

If the requirement does not care about the identifier and wants a general response for any non-null customer ID, a matcher can be used:

```java
import static org.mockito.ArgumentMatchers.anyString;

when(repository.findById(anyString())).thenReturn(null);
```

However, using `anyString()` too broadly can mask a bug where the SUT passes the wrong ID. When the ID matters to business logic, using a concrete argument `"C-1"` or `eq("C-1")` expresses the expectation more accurately.

**Note on strict stubbing:** When using `MockitoExtension` with default strict stubs, calling with a different argument from a declared stub can be flagged as a stubbing argument mismatch (`PotentialStubbingProblem`) in certain situations. That is why the snippet above uses a manually created mock rather than a strict extension context. Do not rely on "wrong parameter still falls back to null" in tests; configure the right data and let strictness help catch mistakes.

## 6. With `List`, `Optional`, and primitives, the difference is clearer

Not every unstubbed call returns `null`. This is an important reason to distinguish **unstubbed** from **intentionally returning `null`**:

```java
CustomerRepository repository = org.mockito.Mockito.mock(CustomerRepository.class);

// With modern Mockito's standard default answer:
repository.findActive();                 // Empty list, not null.
repository.findOptionalById("C-1");     // Optional.empty().
repository.countActive();                // 0L.
repository.existsById("C-1");           // false.

// Intentionally overriding the default response with null:
org.mockito.Mockito.when(repository.findActive()).thenReturn(null);
org.mockito.Mockito.when(repository.findOptionalById("C-1"))
        .thenReturn(null);

repository.findActive();                 // null.
repository.findOptionalById("C-1");     // null, NOT Optional.empty().
```

If the SUT calls `findActive().size()`, the default empty list yields `0`, whereas stubbing `thenReturn(null)` throws `NullPointerException`. For a method returning `Optional<Customer>`, `null` violates the very purpose of `Optional`: representing potential absence with `Optional.empty()`.

Prefer modeling the contract with the right data type:

```java
when(repository.findActive()).thenReturn(java.util.List.of());
when(repository.findOptionalById("C-1"))
        .thenReturn(java.util.Optional.empty());
when(repository.countActive()).thenReturn(0L);
when(repository.existsById("C-1")).thenReturn(false);
```

These statements may match current default values, yet they clarify test intent when genuinely needed. Do not add stubbing for methods the SUT does not call, as that clutters setup and can trigger unused-stubbing warnings.

For primitives like `int` or `boolean`, **`null` is not a valid value of the return type**. Do not try to use `thenReturn(null)` to represent "absent" on such methods; instead, design the contract with `Optional`, an appropriate object type, or an exception if business logic needs to distinguish missing data from `0`/`false`.

## 7. Strict stubbing, `verify`, and the risk of false-green tests

`MockitoExtension` normally applies strict stubbing. When a response is declared but no invocation uses it, Mockito can report `UnnecessaryStubbingException`:

```java
@Test
void invalidIdDoesNotUseRepository() {
    // Redundant stubbing: SUT throws exception before calling repository.
    when(repository.findById("C-1")).thenReturn(null);

    CustomerDisplayService service = new CustomerDisplayService(repository);
    assertThrows(IllegalArgumentException.class,
            () -> service.displayName(" "));
}
```

This example requires `import static org.junit.jupiter.api.Assertions.assertThrows;` if placed into the test class in Section 4. In a real test, **remove the redundant `when(...)` statement**. Mockito has no stubbing to evaluate if you declare nothing at all; thus strictness cannot know on its own that you **forgot** to set up a `null`-returning scenario.

`verify(repository).findById("C-1")` only verifies that the SUT called the right method and argument. It **does not distinguish** whether the call returned `null` via the default answer or via `thenReturn(null)`. Nor is there any need to add `verify(...)` to every test just to re-verify a detail already proven by business outcomes. Only verify interactions when calling the dependency is itself a contract that must be guaranteed.

When you want to inspect whether a mock was configured during diagnostics, Mockito's stubbing inspection API such as `mockingDetails(repository).getStubbings()` can be used; that is a setup-debugging tool and **should not be turned into a business assertion**. Good tests describe scenarios through data and user-observable outcomes.

## 8. When you need to spot unstubbed calls immediately

At boundaries where every call must have an explicit response in tests, you can use a **custom default answer** to fail-fast instead of silently returning `null`:

```java
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

CustomerRepository repository = mock(CustomerRepository.class, invocation -> {
    throw new AssertionError(
            "Unstubbed call: " + invocation.getMethod().getName());
});

// When every unconfigured call throws an error,
// use doReturn(...).when(...) to avoid calling the mock during stub setup.
doReturn(null).when(repository).findById("C-1");

CustomerDisplayService service = new CustomerDisplayService(repository);
assertEquals("Khách chưa xác định", service.displayName("C-1"));
```

If the SUT calls `findById("C-2")` or another unconfigured method, this default answer throws `AssertionError` and exposes the missing setup. This is an **intentional diagnostic technique**, not a configuration suited for every unit test. Some tests intentionally assert outcomes even when a collaborator receives incidental calls; an overly strict default answer can make them brittle during refactoring.

Additionally, Mockito offers `RETURNS_SMART_NULLS` to help trace certain uses of unstubbed objects; it has limits depending on return type and mockability. Do not treat a smart null as a business value or assume it works identically for every class.

## 9. How to choose stubbing aligned with the contract

| Test goal | Recommended approach | Reason |
| --- | --- | --- |
| Must test "customer does not exist" branch with legacy API returning `null` | `when(repository.findById("C-1")).thenReturn(null)` | Clearly states the expected indirect input |
| Must test "customer exists" branch | `thenReturn(new Customer(...))` | Verifies the path with real data |
| Method has an `Optional<Customer>` contract | `thenReturn(Optional.empty())` | Respects the `Optional` contract |
| Method returns a collection when empty | `thenReturn(List.of())` when clarifying the scenario | Avoids confusing an empty collection with `null` |
| Dependency does not participate in the path under test | No need to stub | Avoids `UnnecessaryStubbingException` and redundant setup |
| Must catch every unconfigured call | Consider fail-fast default answer | Catches missing test data as soon as called |
| Only need to check business output, no interaction requirement | Assert output; do not add mechanical verifies | Tests are less affected by refactoring |

A design note: do not choose `null` simply because Mockito returns it by default. **The dependency's contract** must define the meaning of `null`, an empty list, `Optional.empty()`, or an exception. For new APIs, `Optional<Customer>` clearly expresses "not found" if it fits project conventions; for legacy APIs, you may need to keep stubbing `null` to mirror real behavior.

## 10. Self-check exercises

1. **Spot a false-green test:** Remove `when(repository.findById("C-1")).thenReturn(null)` from `explicitNullDocumentsMissingCustomerScenario`. Does the test still pass? Explain why that does not prove the scenario was explicitly set up.
2. **Check unstubbed mismatch values:** Manually create `mock(CustomerRepository.class)`, stub only `findById("C-1")`, then call `findById("C-2")`. What is the source of the second return value? How does the result change if the default answer is replaced with fail-fast?
3. **Distinguish empty collection and `null`:** Observe `repository.findActive()` on an unstubbed mock, then configure `thenReturn(null)`. If the SUT calls `.size()`, how do the two cases differ?
4. **Respect `Optional`:** Write a stub for `findOptionalById("C-9")` when absent. Why is `Optional.empty()` more appropriate than `null`?
5. **Use strict stubs properly:** Write a test calling `service.displayName(" ")` and accidentally stub the repository. Observe the unused stubbing, then delete the `when(...)` line and rerun.

**Remember:** In Mockito, leaving behavior unstubbed lets the *default answer* decide the outcome; `thenReturn(null)` is an **intentionally arranged `null` response for matching invocations**. Both approaches sometimes yield the same runtime value, yet they do not carry the same meaning in test design. Stick to the dependency's contract, declare important indirect inputs, and remove unrelated stubbing to avoid false-green or brittle tests.