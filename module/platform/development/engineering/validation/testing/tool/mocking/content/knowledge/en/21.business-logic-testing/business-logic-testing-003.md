# Simulating Found, Not Found, and Invalid Data

In Java unit tests with Mockito, a lookup operation like `repository.findById(id)` does not only have a "found" outcome. The same method can return a valid record, no record, a corrupted record, or throw an infrastructure exception. Moreover, **user input may already be invalid even before the query runs**. If tests lump these situations together, business bugs are easily hidden by a mock's default return values.

This lesson guides you through writing clear scenarios with `Optional.of(...)`, `Optional.empty()`, `thenThrow(...)`, and JUnit 5 assertions, while using `verify(...)` and `verifyNoInteractions(...)` to protect side effects. The focus is not on creating as many mocks as possible, but on **driving the real service deliberately through every business branch**.

> Practical rule: **"Not found" is a valid query outcome; "invalid data" is usually a separate issue requiring its own handling policy.** Do not substitute `null`, `Optional.empty()`, and exceptions for one another if the API contract does not allow it.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify invalid input, found, not found, invalid returned record, and dependency failure.
2. Stub an `Optional<T>` method using `Optional.of(row)` or `Optional.empty()` according to the scenario.
3. Verify outcomes on the **real service**, not merely confirm a mock returns stubbed data.
4. Use `assertThrows` to check invalid data and dependency exceptions; avoid confusing these errors with not-found cases.
5. Verify **the repository is not queried** when input is rejected early.
6. Verify **no side effects are emitted** when a record is not found or stored data is corrupted.
7. Use `@ParameterizedTest` for classes of invalid data and boundary values.
8. Identify false positives caused by Mockito default answers, overly broad matchers, or redundant stubs.
9. Know when to use an in-memory fake instead of dozens of scattered stubbings.
10. Design tests detailed enough to catch real bugs while staying resilient to refactoring.

## 2. Distinguishing Five Common Outcomes

Consider the `findProfile(customerId)` request:

| Scenario | Input data | Repository response | Expected service behavior |
| --- | --- | --- | --- |
| Valid record found | `"C-42"` | `Optional.of(validRow)` | Return `Optional.of(profile)` and record a view audit |
| Not found | `"C-404"` | `Optional.empty()` | Return `Optional.empty()`, do not record a successful view |
| Invalid input | `null`, `""`, whitespace-only | **Must not be called** | Throw `IllegalArgumentException` before any I/O |
| Invalid record | `"C-42"` | `Optional.of(row)` missing name/email or mismatched ID | Throw a data error; do not publish a valid profile |
| Dependency error | `"C-42"` | Repository throws exception or violates contract by returning `null` instead of `Optional` | Report appropriate error; do not turn it into "not found" |

Here, choosing to **return `Optional.empty()` when not found** is the specific contract of this example. Other APIs might use `NotFoundException` or a `Result` type; tests must follow the application's actual contract rather than assuming every system returns `Optional`.

A simple decision diagram:

```mermaid
flowchart TD
    A["Service receives customerId"] --> B{"Valid input?"}
    B -- "No" --> C["IllegalArgumentException; do not call ports"]
    B -- "Yes" --> D["repository.findById(id)"]
    D --> E{"Response?"}
    E -- "Optional.empty()" --> F["Return Optional.empty(); no audit"]
    E -- "Optional.of(row)" --> G{"Valid record?"}
    G -- "No" --> H["InvalidCustomerDataException; no audit"]
    G -- "Yes" --> I["Build profile, audit, and return Optional.of(profile)"]
    E -- "Repository exception/null Optional" --> J["Report dependency/contract error"]
```

The diagram is the **exercise specification**, not a mandatory Mockito rule. Choose the business behavior first, then write the stubbing.

## 3. Identifying the SUT vs. Test Doubles

Suppose we have three components:

- `CustomerProfileService`: contains validation, data mapping, and the decision to write an audit. This is the **SUT** and must run for real.
- `CustomerRepository`: typically queries a database. In unit tests, it is a **mock**.
- `ProfileAudit`: typically emits an event or writes a business log. In unit tests, it is also a **mock**.

Separating dependencies via the constructor:

```text
JUnit 5 test
    |
    v
CustomerProfileService (REAL instance)
    |                   |
    v                   v
CustomerRepository   ProfileAudit
(Mockito mock)       (Mockito mock)
```

Verifying that the repository was called is helpful, but **asserting the service's output is what tells you the business branch works correctly**. If a mock always returns `Optional.empty()`, a test that only runs `verify(repository).findById(...)` cannot prove the "not found" logic was handled accurately.

### Mock, stub, and fake in this context

| Test double type | Illustration | Reason to use |
| --- | --- | --- |
| Mock | `mock(CustomerRepository.class)` | Replace repository and verify calls |
| Stub | `when(repo.findById("C-42")).thenReturn(Optional.of(row))` | Control data for a scenario |
| Fake | `MapBackedCustomerRepository` | Store data in memory with relatively realistic behavior |
| Spy | `spy(realRepository)` | Run real implementation except select calls; usually **unnecessary** here |

**A mock can be used as a stub**: when you write `when(...).thenReturn(...)`, you are configuring the mock's return behavior. Do not assume mock and stub are always separate Java types or APIs.

## 4. Java 17 Data Model

We use two `record` types: the row from the repository and the public profile returned by the service.

```java
record CustomerRow(String id, String fullName, String email) {
}

record CustomerProfile(String id, String displayName, String email) {
}

interface CustomerRepository {
    java.util.Optional<CustomerRow> findById(String customerId);
}

interface ProfileAudit {
    void profileViewed(String customerId);
}

final class InvalidCustomerDataException extends RuntimeException {
    InvalidCustomerDataException(String message) {
        super(message);
    }
}
```

The `record` types provide value-based `equals(...)` and `hashCode()` over their components, keeping `assertEquals(new CustomerProfile(...), actual)` concise and clear.

**Contract of `CustomerRepository.findById`:**

1. Customer exists → returns `Optional.of(CustomerRow)`.
2. Customer does not exist → returns `Optional.empty()`.
3. **Never returns `null` in place of `Optional`**.
4. When infrastructure cannot serve the query → throws an appropriate error or returns a contract-permitted error type; does not pretend "not found."

The service will also check that the **record's ID matches the queried ID**, and that the name and email are non-blank. These data rules are simple enough for illustration. In a real product, email format checks, PII access permissions, and normalization rules need their own specifications.

## 5. Real SUT: Clearly Branching the Three Main Cases

```java
import java.util.Objects;
import java.util.Optional;

final class CustomerProfileService {
    private final CustomerRepository repository;
    private final ProfileAudit audit;

    CustomerProfileService(
            CustomerRepository repository,
            ProfileAudit audit) {
        this.repository = Objects.requireNonNull(repository);
        this.audit = Objects.requireNonNull(audit);
    }

    Optional<CustomerProfile> findProfile(String customerId) {
        // 1. Reject invalid input before touching dependencies.
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid customer ID");
        }

        // 2. Repository returns Optional, must not return null.
        Optional<CustomerRow> result = repository.findById(customerId);
        if (result == null) {
            throw new IllegalStateException(
                    "Repository violated Optional contract");
        }

        // 3. Not found is a valid outcome.
        if (result.isEmpty()) {
            return Optional.empty();
        }

        // 4. Found: validate data before exposing the profile.
        CustomerRow row = result.orElseThrow();
        if (!customerId.equals(row.id())
                || row.fullName() == null || row.fullName().isBlank()
                || row.email() == null || row.email().isBlank()) {
            throw new InvalidCustomerDataException(
                    "Corrupted customer record: " + customerId);
        }

        CustomerProfile profile = new CustomerProfile(
                row.id(),
                row.fullName().trim(),
                row.email().trim());

        // Only record a view for a valid profile.
        audit.profileViewed(profile.id());
        return Optional.of(profile);
    }
}
```

**Key SUT decisions:**

- Input validation executes **before** the repository. This lets invalid-input scenarios avoid creating any stubbing.
- Not found **is not a data error**: returns `Optional.empty()`.
- Found, but critical fields are invalid: throws `InvalidCustomerDataException`.
- Repository returns `null` instead of `Optional`: this is a **dependency contract violation**, distinct from not found.
- Audit is called **only after data is valid**. Tests can verify no "viewed" event is emitted when the profile is missing or corrupted.

In other domains, invalid data might be filtered out, sent to a dead-letter queue, or returned as a specific error code instead of throwing an exception. What matters is that tests **do not collapse corrupted data into not-found unless the contract specifies it**.

## 6. Setting Up JUnit 5 and Mockito for Each Scenario

We use JUnit Jupiter with `MockitoExtension`. Each test receives freshly prepared mocks before `@BeforeEach`; `CustomerProfileService` is instantiated anew with those exact two dependencies.

```java
import java.util.Optional;
import java.util.stream.Stream;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;

import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CustomerProfileServiceTest {
    @Mock CustomerRepository repository;
    @Mock ProfileAudit audit;

    CustomerProfileService service;

    @BeforeEach
    void setUp() {
        service = new CustomerProfileService(repository, audit);
    }

    // @Test methods are presented in the following sections.
}
```

When placing the examples below into an IDE, put **the test methods inside the `CustomerProfileServiceTest` class**, and place `invalidRows()` as a static method inside the same class. The imports here gather all APIs needed across the examples; there is no need to repeat `@ExtendWith` per method.

Notice that `@BeforeEach` **stubs no responses**. Each test method declares the repository behavior it needs. This avoids `UnnecessaryStubbingException` when invalid-input tests never call the repository.

## 7. Scenario 1 — Valid Record Found

### Arrange: return `Optional.of(row)`

```java
@Test
void timThayHoSoHopLeThiTraProfileVaGhiAudit() {
    CustomerRow stored = new CustomerRow(
            "C-42", " Lan Nguyen ", " lan@example.test ");

    when(repository.findById("C-42"))
            .thenReturn(Optional.of(stored));

    // Act: run the real service logic.
    Optional<CustomerProfile> actual =
            service.findProfile("C-42");

    // Assert outcome, including name/email trimming rules.
    assertEquals(
            Optional.of(new CustomerProfile(
                    "C-42", "Lan Nguyen", "lan@example.test")),
            actual);

    // Verify the two key interactions of the success branch.
    verify(repository).findById("C-42");
    verify(audit).profileViewed("C-42");
}
```

Notable points:

1. `Optional.of(stored)` ensures the "found" case is set up **explicitly**.
2. `CustomerProfileService.findProfile(...)` is not mocked; it genuinely validates the record, trims strings, and creates the DTO.
3. `assertEquals(Optional.of(expected), actual)` checks both the contents **and** presence of the result, without blindly calling `actual.get()`.
4. `verify(audit).profileViewed(...)` confirms the side effect only occurs on the success branch.

**Do not replace this with** a test that only checks:

```java
verify(repository).findById("C-42");
```

because a buggy service that always returns `Optional.empty()` yet still queries the repository with the right ID would pass that verification. You must **assert the output**.

## 8. Scenario 2 — Not Found

```java
@Test
void khongTimThayThiTraEmptyVaKhongGhiAudit() {
    when(repository.findById("C-404"))
            .thenReturn(Optional.empty());

    Optional<CustomerProfile> actual =
            service.findProfile("C-404");

    assertTrue(actual.isEmpty());
    verify(repository).findById("C-404");
    verifyNoInteractions(audit);
}
```

The test verifies **two distinct layers of behavior**:

- **Outcome:** the service returns `Optional.empty()` per the "not found" contract.
- **Side effects:** no successful profile view is recorded.

Here, `verifyNoInteractions(audit)` fits because the contract forbids recording a success event on the missing-data branch. It does not impose an ordering on two independent operations or demand verifying every getter.

### Why stub `Optional.empty()` explicitly?

In many modern Mockito versions, methods returning `Optional` **may receive `Optional.empty()` from the default answer even without stubbing**. A test missing `when(...).thenReturn(Optional.empty())` could still pass, masking that the test relies on a default answer.

Writing an explicit stub expresses intent:

```java
when(repository.findById("C-404"))
        .thenReturn(Optional.empty());
```

Do not use a mock "happening to return empty" as a business specification. Strict stubbing also helps catch declared stubs that the code never uses.

## 9. Scenario 3 — Invalid Input, Do Not Call Repository

Invalid input is a **request error**, not a "not found" outcome. In the example, `null`, empty strings, and whitespace-only strings are all rejected:

```java
@ParameterizedTest
@NullAndEmptySource
@ValueSource(strings = {" ", "  ", "\t"})
void idKhongHopLeThiDungTruocKhiGoiPort(String invalidId) {
    assertThrows(IllegalArgumentException.class,
            () -> service.findProfile(invalidId));

    verifyNoInteractions(repository, audit);
}
```

When executed, each parameter is a separate invocation of the `@ParameterizedTest`. `MockitoExtension` prepares the proper lifecycle for each invocation; tests **must not carry interaction state over from a previous input**.

**Strength of this test:** it confirms the service **does not touch the database or audit** for an input known to be invalid. If a developer moves `repository.findById(customerId)` ahead of validation, the test fails.

Do not stub the repository:

```java
// Should not be added to @BeforeEach for all tests:
when(repository.findById("C-42"))
        .thenReturn(Optional.empty());
```

That stubbing is unused in invalid-input tests and can trigger an unused-stubbing error under `MockitoExtension` strictness.

### Do not confuse "invalid" with "nonexistent"

`"C-404"` is a **syntactically valid** ID string that does not exist in storage → `Optional.empty()`.

`"   "` has no useful ID to query → `IllegalArgumentException`.

Maintain separate tests for the two groups because they have **different input conditions and interaction paths**.

## 10. Scenario 4 — Repository Returns a Record with Invalid Data

Finding a row of data **does not mean** that record is valid. Some records may be corrupted due to migrations, manual edits, or adapter bugs.

We use `@MethodSource` to run a set of invalid records with the same expectation: exception thrown and **no audit written**.

```java
static Stream<Arguments> invalidRows() {
    return Stream.of(
            Arguments.of(new CustomerRow(
                    "C-42", "", "lan@example.test")),
            Arguments.of(new CustomerRow(
                    "C-42", "   ", "lan@example.test")),
            Arguments.of(new CustomerRow(
                    "C-42", "Lan Nguyen", null)),
            Arguments.of(new CustomerRow(
                    "C-42", "Lan Nguyen", " ")),
            Arguments.of(new CustomerRow(
                    "C-99", "Lan Nguyen", "lan@example.test"))
    );
}

@ParameterizedTest
@MethodSource("invalidRows")
void timThayNhungBanGhiHongThiKhongGhiAudit(
        CustomerRow invalidRow) {
    when(repository.findById("C-42"))
            .thenReturn(Optional.of(invalidRow));

    assertThrows(InvalidCustomerDataException.class,
            () -> service.findProfile("C-42"));

    verify(repository).findById("C-42");
    verifyNoInteractions(audit);
}
```

Five representative records:

| Record | Error to catch |
| --- | --- |
| `fullName = ""` | Empty name |
| `fullName = "   "` | Whitespace-only name |
| `email = null` | Missing email |
| `email = " "` | Whitespace-only email |
| `row.id = "C-99"` while querying `"C-42"` | Result does not match requested ID |

The test only specifies **required data properties**, without forcing the service to implement a specific `if`-statement order. When refactoring validation into a separate helper while preserving outcomes and side effects, these tests should remain green.

**Do not use `thenReturn(Optional.empty())` to simulate a corrupted record.** Doing so runs the "not found" branch and **never exercises record validation code**.

### Be careful with `Optional.of(null)`

`Optional.of(null)` throws `NullPointerException` itself while setting up the fixture, **before the service runs**. If you need to simulate "repository returned no data," use `Optional.empty()`. If you need to simulate a dependency violating its contract, see Section 11 on returning `null` for the **`Optional` itself**.

## 11. Repository Violates Contract: Returning `null` Instead of `Optional`

A method declared as `Optional<CustomerRow>` must return **a non-null Optional object**. Returning `null` from a repository is a contract violation and should not be interpreted as a not-found result.

We proactively test the ability to detect the bad response:

```java
@Test
void repositoryTraNullOptionalThiBaoLoiHopDong() {
    when(repository.findById("C-42"))
            .thenReturn(null);

    IllegalStateException failure = assertThrows(
            IllegalStateException.class,
            () -> service.findProfile("C-42"));

    assertTrue(failure.getMessage().contains("Optional"));
    verifyNoInteractions(audit);
}
```

This is a **dependency contract failure scenario**, distinct from `Optional.empty()`. Not every application needs a dedicated test for this case: if you trust an adapter already verified by contract tests and want to avoid unnecessary defensive branches, you can simplify the service. However, if the code has a fail-fast rule for malformed responses, verify it intentionally.

**Note:** `thenReturn(null)` in this example returns `null` from a method whose return type is `Optional<CustomerRow>`. It is **not** the same as `Optional.of(null)` and should not be applied outside tests simulating contract violations.

## 12. Repository Failure: Exceptions Are Not "Not Found"

Failing to retrieve data because the database is down does not mean the customer does not exist. If the repository throws an exception, the sample service lets the error propagate; at a minimum, it **must not record a successful audit**.

```java
@Test
void repositoryBiLoiThiKhongGhiAudit() {
    when(repository.findById("C-42"))
            .thenThrow(new IllegalStateException("Database unavailable"));

    IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.findProfile("C-42"));

    assertEquals("Database unavailable", error.getMessage());
    verify(repository).findById("C-42");
    verifyNoInteractions(audit);
}
```

In a real system, you may want to map repository errors to `ServiceUnavailableException` or a domain error with a stable code. In that case, the test should check the **mapped error**, without necessarily matching a driver/database message string. The snippet above simply uses a clear exception to simulate a dependency failure.

**Avoid this anti-pattern:**

```java
try {
    return repository.findById(id);
} catch (RuntimeException ignored) {
    return Optional.empty(); // Can mask an outage as "not found".
}
```

If the contract forbids turning a query error into "not found," the dependency-error test should catch this mistaken catch block.

## 13. Checking Forbidden Side Effects with `verify`/`never`

In the example, `ProfileAudit.profileViewed(id)` is called only after a valid profile has been built. There are three ways to perform negative verification with **different breadths**:

```java
// Must have zero interactions on audit.
verifyNoInteractions(audit);

// Must have no call with this exact method and ID.
verify(audit, never()).profileViewed("C-42");

// Must have no call to profileViewed with any string ID.
verify(audit, never()).profileViewed(anyString());
```

Static imports needed for the last two lines:

```java
import static org.mockito.Mockito.never;
import static org.mockito.ArgumentMatchers.anyString;
```

**Distinction:**

- `verifyNoInteractions(audit)` forbids **every** call on that mock.
- `never().profileViewed("C-42")` forbids only **matching calls**; a call to `profileViewed("C-99")` is not caught by this line.
- `never().profileViewed(anyString())` forbids calls matching `anyString()`, though the `anyString()` matcher **does not match `null`** in modern Mockito versions. If you need to forbid the method regardless of value, use an appropriate matcher strategy or `verifyNoInteractions` if zero calls are allowed.

If `audit` also has a `recordRejected(...)` method allowed on error branches, `verifyNoInteractions(audit)` will be **too strict**. In that case, verify the forbidden method and the allowed method separately.

Do not add `verifyNoMoreInteractions(repository, audit)` just to "lock down" the whole implementation when the contract permits logging or other auxiliary operations.

## 14. Is `ArgumentCaptor` Mandatory in This Test?

No. For simple arguments, `verify(audit).profileViewed("C-42")` is usually the most readable.

However, if you want to practice `ArgumentCaptor` to inspect data **after the SUT runs**, you can write:

```java
import org.mockito.ArgumentCaptor;

@Test
void captureIdTruyenSangAudit() {
    when(repository.findById("C-42"))
            .thenReturn(Optional.of(new CustomerRow(
                    "C-42", "Lan Nguyen", "lan@example.test")));

    service.findProfile("C-42");

    ArgumentCaptor<String> idCaptor =
            ArgumentCaptor.forClass(String.class);
    verify(audit).profileViewed(idCaptor.capture());

    assertEquals("C-42", idCaptor.getValue());
}
```

This example verifies the same contract as literal verification. `ArgumentCaptor` has greater value when an event contains multiple fields, such as `ProfileViewedEvent(customerId, occurredAt, actorId)`: then the test can capture the DTO and assert each important property.

**Do not use a captor as the default stubbing mechanism** to enter a branch. Stubbing defines the **repository's response**; a captor verifies **what the SUT emitted** after Act.

## 15. Matchers Must Help Test Correctly, Not Hide Bugs

For a specific lookup test:

```java
when(repository.findById("C-42"))
        .thenReturn(Optional.of(row));
```

is usually better than:

```java
when(repository.findById(anyString()))
        .thenReturn(Optional.of(row));
```

if what you are checking is that the service **queries the right customerId**. The `anyString()` matcher is broader and could let the SUT pass the wrong ID while the test still takes the "found" branch.

If there are multiple parameters and you need a matcher for one of them:

```java
// Illustrative separate API; not part of CustomerRepository in the main example.
when(searchPort.lookup(eq("C-42"), anyString()))
        .thenReturn(Optional.of(row));
```

When a Mockito call uses a matcher, use matchers for **all parameters** in that call (such as `eq(...)` for fixed values). The snippet above assumes a `searchPort.lookup(String, String)` returning `Optional<CustomerRow>`; do not paste it into the main test class without declaring the corresponding port.

In the "not found" branch, you sometimes want to test **multiple different IDs**:

```java
when(repository.findById(anyString()))
        .thenReturn(Optional.empty());
```

This can be reasonable for a test verifying "any syntactically valid ID without a record." Even then, **verify the actual ID** passed if ID accuracy is part of the contract.

## 16. `thenAnswer` When Different Responses Are Needed by ID

If one test needs to look up multiple customers in **a single run**, you can use a simple `Answer` reading the parameter:

```java
java.util.Map<String, CustomerRow> rows = java.util.Map.of(
        "C-42", new CustomerRow(
                "C-42", "Lan Nguyen", "lan@example.test"),
        "C-43", new CustomerRow(
                "C-43", "Minh Tran", "minh@example.test"));

when(repository.findById(anyString()))
        .thenAnswer(invocation -> {
            String id = invocation.getArgument(0, String.class);
            return Optional.ofNullable(rows.get(id));
        });

assertEquals(
        Optional.of(new CustomerProfile(
                "C-42", "Lan Nguyen", "lan@example.test")),
        service.findProfile("C-42"));

assertTrue(service.findProfile("C-404").isEmpty());
```

In this snippet:

- `getArgument(0, String.class)` reads the actual ID of the call.
- `Map.get(id)` returns the record or `null`.
- `Optional.ofNullable(rows.get(id))` creates `Optional.of(row)` when present and `Optional.empty()` when absent.
- The assertions exercise the **real service**, not just Map or mock behavior.

**Only use an `Answer` if dynamic responses make the test clearer.** With one found ID and one missing ID, two explicit stubbings are usually simpler. When the dataset is complex or requires mutable state, an in-memory fake can be easier to maintain than a long lambda.

## 17. In-Memory Fake: Replacing Scattered Stubbings

When lookup logic needs multiple keys and state, you can write a fake that genuinely stores data in memory:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryCustomerRepository implements CustomerRepository {
    private final Map<String, CustomerRow> rows = new HashMap<>();

    void put(CustomerRow row) {
        rows.put(row.id(), row);
    }

    @Override
    public Optional<CustomerRow> findById(String id) {
        return Optional.ofNullable(rows.get(id));
    }
}
```

The test can construct:

```java
InMemoryCustomerRepository fake = new InMemoryCustomerRepository();
fake.put(new CustomerRow(
        "C-42", "Lan Nguyen", "lan@example.test"));

ProfileAudit audit = mock(ProfileAudit.class);
CustomerProfileService service =
        new CustomerProfileService(fake, audit);

assertTrue(service.findProfile("C-42").isPresent());
assertTrue(service.findProfile("C-404").isEmpty());
```

**Trade-offs:**

- Mock/stub: great when you only need a few fixed responses and want to verify select calls.
- Fake: good when looking up many records, adding/deleting, or simulating stable state.
- Integration test: necessary to verify SQL, constraints, serialization, and transactions of the real repository.

An in-memory fake **does not automatically prove the real database has the same semantics**. For instance, duplicate-key behavior, collation, or transactions may differ. Keep fakes simple and write contract/integration tests for critical adapters.

## 18. Building a Test Matrix by Input and Returned Data

A decision table helps prevent missing branches:

| Input | Repository | Outcome | Successful audit |
| --- | --- | --- | --- |
| `"C-42"` | Valid row | `Optional.of(profile)` | 1 time |
| `"C-404"` | `Optional.empty()` | `Optional.empty()` | No |
| `null` | Not called | `IllegalArgumentException` | No |
| `""` | Not called | `IllegalArgumentException` | No |
| `"  "` | Not called | `IllegalArgumentException` | No |
| `"C-42"` | Row missing name | `InvalidCustomerDataException` | No |
| `"C-42"` | Row missing email | `InvalidCustomerDataException` | No |
| `"C-42"` | Row wrong ID | `InvalidCustomerDataException` | No |
| `"C-42"` | `null` instead of `Optional` | `IllegalStateException` | No |
| `"C-42"` | Throws exception | Error preserved or clearly mapped | No |

This is a **deliberate coverage pattern**; you do not need a duplicate standalone test for each row if you can group them with `@ParameterizedTest` while keeping tests readable. However, avoid one "mega-test" covering many branches where failures make it hard to tell which data failed.

### Designing boundary data

- Input `"C-42"`: valid.
- Input `""`/`"   "`: invalid.
- Name `"Lan Nguyen"`: valid.
- Name `"  Lan Nguyen  "`: valid, trimmed per contract.
- Name `null`/`""`/`"   "`: corrupted.
- Email `"lan@example.test"`: non-blank, valid per the **example's minimal rule**.
- Email `" "` or `null`: corrupted.
- Row ID not equal to queried ID: corrupted, even if remaining fields are valid.

**Caution:** `String.isBlank()` handles whitespace according to Java's definition; if the domain also requires regex ID formats, case normalization, or RFC-compliant emails, add corresponding tests and avoid overly broad matchers.

## 19. Strict Stubbing Makes Scenario Tests Clearer

`MockitoExtension` typically uses strict stubbing to detect unused stub declarations or argument mismatches. This is particularly helpful for early-validation scenarios.

### Anti-pattern: stubbing all branches in `@BeforeEach`

```java
@BeforeEach
void setUp() {
    service = new CustomerProfileService(repository, audit);
    when(repository.findById("C-42"))
            .thenReturn(Optional.empty());
}
```

A `null` input test will not call the repository. This stubbing can cause `UnnecessaryStubbingException` after the test finishes because it was never used.

### Better practice

```java
@BeforeEach
void setUp() {
    service = new CustomerProfileService(repository, audit);
}

@Test
void khongTimThay() {
    when(repository.findById("C-404"))
            .thenReturn(Optional.empty());
    assertTrue(service.findProfile("C-404").isEmpty());
}
```

In each test, create only **stubbings that serve the branch under test**. If a mismatch appears, first ask whether the service passed the right ID, rather than replacing a literal with `anyString()` just to make the test green.

`lenient()` has a place when a shared stubbing cannot reasonably be split, but lenient mode should not be enabled across an entire test class just to ignore redundant fixtures.

## 20. Common Mistakes When Simulating Lookups

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Not stubbing not-found, relying on Mockito returning `Optional.empty()` | Test may pass via default answer, failing to express the scenario | Stub `Optional.empty()` explicitly |
| Using `thenReturn(null)` to simulate not found | Violates the contract of a method returning `Optional` | Use `Optional.empty()` |
| Using `Optional.of(null)` | Throws NPE right during Arrange | Use `Optional.empty()` or a concrete record |
| Using `Optional.empty()` for corrupted rows | Never exercises record validation | Return `Optional.of(invalidRow)` |
| Treating every repository exception as not-found | Can mask outages or data errors | Classify dependency errors separately |
| Only `verify(repository).findById(...)` | Does not prove mapping/validation results | Add `assertEquals`/`assertThrows` |
| Mocking `CustomerProfileService` too | Business logic does not execute | Use real service; mock repository/audit |
| `anyString()` for every query | Can mask passing the wrong ID | Use literals/`eq` or verify the ID |
| Calling `actual.get()` before checking | Test fails with a confusing `NoSuchElementException` | Compare `Optional.of(expected)` or check `isPresent` first |
| Writing audit even when data is corrupted | Publishes a false success | Verify no audit on errors |
| Using `verifyNoInteractions(repository)` on not-found branch | Confused with invalid-input branch | Not-found **must call** the repository |
| Stubbing in shared setup unused by many tests | Flagged by strict stubbing; fixture hard to read | Stub inside each test method |
| `verifyNoMoreInteractions` everywhere | Tests break when valid operations are added | Only forbid interactions per contract |
| Using identical data across all branches | Fails to catch mixed-up IDs/results | Use contrasting data and intentionally broken rows |
| Testing only found/not-found, skipping corrupted data | Data defects go unprotected | Add tests for missing-field or mismatched-ID rows |

**When a test turns red**, distinguish where the failure happened:

1. **Arrange:** `Optional.of(null)`, bad test data, or wrong stubbing.
2. **Act:** service threw the wrong exception, called the wrong ID, or took the wrong branch.
3. **Assert:** output/mapping is incorrect.
4. **Verify:** missing or unexpected side effects.
5. **Teardown/strictness:** unused stub or configuration mismatch.

Read the root error before changing matchers or switching `@Mock` to a spy.

## 21. Verifying Business Logic Instead of Locking Implementation Details

A good test should **fail when business logic is wrong**, yet **not fail over harmless refactoring**.

| Production change | Should test fail? | Reason |
| --- | --- | --- |
| Service stops checking blank email on found records | **Yes** | Could return a corrupted profile |
| Service sends audit when not found | **Yes** | Violates side-effect contract |
| Service calls repository before rejecting blank ID | **Yes** | Violates early validation |
| Service returns `Optional.empty()` when repository throws | **Yes** if contract forbids it | Masks infrastructure failure |
| Service changes name/email trim helper while output stays identical | **No** | Internal logic changed, contract kept |
| Service swaps order of two validations with same error and no side effects | **Not necessarily** | No need to lock internal order |
| Repository switches from JDBC to HTTP adapter | **No** for service unit tests | Service only knows `CustomerRepository` |
| Adding an independent, unforbidden metric | **Not necessarily** | Avoid broad `verifyNoMoreInteractions` |

One way to check suite strength is to imagine **mutations**:

- Delete `if (result.isEmpty()) return Optional.empty();`.
- Remove `row.email().isBlank()` validation.
- Call `audit.profileViewed(...)` before validation.
- Replace `repository.findById(customerId)` with a hardcoded ID.
- Turn repository exceptions into empty.

The test suite should have at least one assertion/verification catching each mutation **if** it violates the contract. This is a better measure of test quality than counting `verify(...)` lines.

## 22. Practice Exercise: Testing Order Lookup

Given the interfaces and models:

```java
record OrderRow(
        String orderId,
        String buyerEmail,
        long amountVnd) {
}

interface OrderRepository {
    Optional<OrderRow> findById(String orderId);
}

interface OrderReadAudit {
    void orderRead(String orderId);
}

record OrderView(
        String orderId,
        String buyerEmail,
        long amountVnd) {
}
```

Write `OrderQueryService.find(String orderId)` accepting the repository and audit via constructor, returning `Optional<OrderView>` per the contract:

1. `orderId` is `null`, empty, or whitespace-only → `IllegalArgumentException` and do not call any port.
2. `OrderRepository.findById(...)` returns `Optional.empty()` → return `Optional.empty()`, do not call audit.
3. Returns valid `Optional.of(row)` (matching ID, non-blank email, `amountVnd > 0`) → return `Optional.of(view)` and call `orderRead(orderId)` once.
4. Returns row with `amountVnd <= 0`, blank email, or mismatched ID → throw `InvalidOrderDataException`, do not call audit.
5. Repository throws an error → do not convert to "not found"; do not call audit.
6. Repository returns `null` instead of `Optional` → fail-fast according to your policy, do not report "not found."

### Tests to include

- **Found:** stub `findById("O-7")` returning a valid `OrderRow`, assert full `OrderView`, and verify audit.
- **Not found:** stub `findById("O-404")` returning `Optional.empty()`, assert empty, and verify no audit.
- **Invalid input:** `@ParameterizedTest` for `null`, `""`, and `" "`; verify zero interactions with repository/audit.
- **Invalid row:** `@MethodSource` for zero amount, negative amount, blank email, and mismatched ID; assert exception and no audit.
- **Dependency error:** stub `thenThrow(...)` and verify appropriate exception/error mapping.
- **Null Optional:** test how the service detects a dependency violating its contract.

### Self-check questions

1. Why is `Optional.empty()` different from `null` returned by a method returning `Optional<T>`?
2. Why should you mock the **repository**, yet not mock the class containing `OrderQueryService` logic?
3. In which branch is `verifyNoInteractions(repository)` appropriate, and in which branch is it wrong?
4. If a record exists with amount equal to 0, should you stub `Optional.empty()` or `Optional.of(invalidRow)` to test validation?
5. How does `@MethodSource` help when multiple invalid rows must produce the same outcome?
6. If the repository is called properly yet email is mapped wrong, which verification is **insufficient** and which assertion catches the bug?
7. When the test dataset grows large, when is an in-memory fake clearer than many stubbings?

## 23. Checklist Before Completing a Lookup Test

Review for yourself:

1. **Are scenarios named after business outcomes**, rather than Mockito APIs?
2. **Are valid and invalid inputs clearly separated**?
3. **Is not-found stubbed explicitly** with `Optional.empty()`?
4. **Is found stubbed with an appropriate record** and asserted on the mapped DTO?
5. **Is a corrupted row actually returned** to run validation, rather than disguised as empty?
6. **Do dependency errors have their own path**, instead of being swallowed?
7. **Are ports that should not be called** negatively verified on invalid/not-found branches?
8. **Do mocks replace only dependencies**, while the real service runs during Act?
9. **Are there no redundant shared stubs** and no overly broad matchers?
10. **Do tests reflect the contract**, without enforcing irrelevant operation order?

If any question lacks a clear answer, redefine the business contract or add a small focused test for that branch, rather than increasing mock complexity.

## 24. Summary

In business logic testing, **found**, **not found**, and **invalid data** are distinct scenarios and must be simulated with distinct data. `Optional.of(validRow)` sends the service down the success branch; `Optional.empty()` triggers the not-found branch; `Optional.of(invalidRow)` forces the service to execute stored-data validation. Invalid input should be stopped before I/O, while an exception or `null` from the repository is a **dependency/contract failure**, not a not-found result.

Mockito provides `when(...).thenReturn(...)`, `thenThrow(...)`, and `verify(...)` to construct controlled branches. JUnit 5 provides `assertEquals`, `assertThrows`, and parameterized tests to assert outcomes. Combining them on the **real SUT**, with output assertions and appropriately scoped side-effect verification, produces a test suite that catches business bugs while remaining durable across adapter changes and code refactoring.
