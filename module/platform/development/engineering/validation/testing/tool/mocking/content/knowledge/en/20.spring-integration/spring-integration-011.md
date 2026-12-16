# Why Mocks Do Not Prove Transactions, Security, or Real Configuration

## Learning Objectives

Mockito helps isolate dependencies in Java unit tests: we control how mocks respond via `when(...).thenReturn(...)`, check calls with `verify(...)`, and use `ArgumentCaptor` to inspect the data the SUT sent. These tools are very helpful, yet **a mock is not a database, a Spring Security filter chain, a transaction manager, or a Spring `ApplicationContext`**.

In the **Spring Integration** chapter of the test doubles and Mockito practice module, this lesson helps you:

- State precisely what a unit test with mocks **proves** and what it **does not prove**.
- Explain why calling a `@Service` directly via `new` does not test the effect of `@Transactional`, `@PreAuthorize`, or bean configuration.
- Distinguish **business logic**, **Spring proxies/interceptors**, **database transactions**, **security filters**, and **configuration binding**.
- Write JUnit 5 + Mockito tests that verify outputs and boundary interactions properly, without mistaking `verify(repository).save(...)` for proof that data was committed.
- Pick Spring context tests, MVC/security tests, or database integration tests matching the requirement to verify.
- Recognize scenarios where replacing a real bean with `@MockitoBean`/`@MockBean` removes evidence about real infrastructure.
- Structure a **multi-layered, just-enough** testing strategy that stays fast and resilient during refactoring.

## 1. Two Different Kinds of Evidence

Consider a test:

```java
when(repository.save(any(Order.class))).thenReturn(savedOrder);

Order result = service.createOrder(command);

verify(repository).save(any(Order.class));
assertEquals(savedOrder, result);
```

If `repository` is a Mockito mock and `service` is a real object, this test tells you:

1. `service.createOrder(...)` executed up to the `repository.save(...)` call with an argument matching the matcher.
2. The service returned `savedOrder` that the test **actively stubbed**.

It **does not** prove:

- A record was inserted/updated in the database.
- A transaction committed or rolled back properly on error.
- Spring injected the right repository or created a transaction proxy.
- The caller was authenticated and authorized.
- Real profiles, environment variables, or YAML properties were loaded properly.

This is not a Mockito flaw. It is the **boundary of unit tests using test doubles**: a mock implements the contract declared by the test, rather than operating the system it stands in for.

| Test Observation | Valid Conclusion | Invalid Inference |
|---|---|---|
| `verify(repository).save(draft)` PASSES | SUT called the mock with that data | The row exists after commit |
| `when(...).thenThrow(ex)` makes SUT throw | SUT's error-handling branch ran | The real database rolled back |
| `verify(gateway).charge(...)` PASSES | SUT asked the mock to charge | The real payment system collected funds |
| Calling a `@PreAuthorize` method via `new` succeeds | Java logic ran without Spring interceptor | Production security permits access |
| Passing `new TransferLimits(500_000)` to constructor | Logic uses this value properly | Spring bound `transfer.max-cents` from real configuration |

## 2. Three Boundaries You Must Distinguish

```mermaid
flowchart TD
    U["JUnit 5 + Mockito unit test"] --> S["Real Java SUT: new TransferService(...)"]
    S --> M["Repository mock / Audit mock"]
    M --> Q["Calls recorded; answers stubbed"]
    C["Spring Context Test"] --> P["Spring bean / proxy / interceptor"]
    P --> I["Security & Transaction infrastructure"]
    I --> D["Real repository / DB or integrated system"]
```

**Boundary 1 — Java logic.** Validation, calculations, conditional branches, data transformations, and decisions to call dependencies can be tested using a real SUT + Mockito.

**Boundary 2 — Spring mechanisms.** Dependency injection, bean selection, proxies, transaction advice, method security, and property binding are verified only when those Spring mechanisms actually participate in the execution path.

**Boundary 3 — Out-of-process infrastructure.** SQL queries, transaction commits, HTTP, message brokers, or real emails require appropriate integration tests; merely creating a Spring context does not automatically turn a mock into a real system.

A test with a Spring context that replaces every repository with mocks still **cannot verify transactions on real data**. Conversely, a context-free unit test can verify the service's transfer rules very effectively.

## 3. Running Example: Money Transfer Service

Suppose an application has a service that must:

- Only allow users with the `TRANSFER_WRITE` authority to transfer money.
- Transfer within a transaction: if an error occurs during credit, debit changes must not commit.
- Read the transfer limit from application configuration.
- Emit an audit event after processing.

This example illustrates **different types of evidence**; it is not a complete production transfer design (which would also require concurrency control, idempotency, locking, and post-commit event publishing).

### 3.1. Dependencies and Configuration

```java
record TransferCommand(String from, String to, long cents) {}
record TransferReceipt(String from, String to, long cents) {}

interface AccountLedger {
    long balanceCents(String accountId);
    void debit(String accountId, long cents);
    void credit(String accountId, long cents);
}

interface TransferAudit {
    void record(TransferReceipt receipt);
}
```

The transfer limit is represented by an immutable configuration object:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "transfer")
public record TransferLimits(long maxCents) {}
```

Example application configuration:

```yaml
transfer:
  max-cents: 500000
```

For real Spring to instantiate `TransferLimits` from properties, the application also needs to **register the `@ConfigurationProperties` bean**, such as via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(TransferLimits.class)`. The annotation on the record **alone** does not prove the object was bound in any test.

### 3.2. Service with Transactions and Method Security

```java
import java.util.Objects;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {
    private final AccountLedger ledger;
    private final TransferAudit audit;
    private final TransferLimits limits;

    public TransferService(
            AccountLedger ledger,
            TransferAudit audit,
            TransferLimits limits) {
        this.ledger = Objects.requireNonNull(ledger);
        this.audit = Objects.requireNonNull(audit);
        this.limits = Objects.requireNonNull(limits);
    }

    @Transactional
    @PreAuthorize("hasAuthority('TRANSFER_WRITE')")
    public TransferReceipt transfer(TransferCommand command) {
        if (command == null || command.from() == null
                || command.to() == null
                || command.from().isBlank() || command.to().isBlank()
                || command.from().equals(command.to())
                || command.cents() <= 0
                || command.cents() > limits.maxCents()) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        long available = ledger.balanceCents(command.from());
        if (available < command.cents()) {
            throw new IllegalStateException("Insufficient balance");
        }

        ledger.debit(command.from(), command.cents());
        ledger.credit(command.to(), command.cents());

        TransferReceipt receipt = new TransferReceipt(
            command.from(), command.to(), command.cents()
        );
        audit.record(receipt);
        return receipt;
    }
}
```

In Java code, both `@Transactional` and `@PreAuthorize` are **metadata** for Spring. Their enforcement depends on the bean being managed via appropriate infrastructure/proxies; writing the annotation does not automatically cause Java to open a transaction or check roles when calling an object instantiated with `new`.

**Business note:** if `TransferAudit` sends an email or message to an external system **before commit**, a database rollback will not automatically retract that message. A strategy such as transactional outbox or after-commit hooks is needed when the requirement is "do not emit events for rolled-back transactions."

## 4. Pure Unit Tests: What Is Protected?

Use `MockitoExtension` to create mocks and constructor injection to construct the real SUT:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class TransferServiceUnitTest {
    @Mock AccountLedger ledger;
    @Mock TransferAudit audit;
    private TransferService service;

    @BeforeEach
    void setUp() {
        // Object constructed by the test, not a Spring-bound bean.
        TransferLimits limits = new TransferLimits(500_000L);
        service = new TransferService(ledger, audit, limits);
    }

    @Test
    void debitsAndCreditsTheExpectedAccounts() {
        when(ledger.balanceCents("A")).thenReturn(200_000L);

        TransferReceipt result =
            service.transfer(new TransferCommand("A", "B", 30_000L));

        assertEquals(new TransferReceipt("A", "B", 30_000L), result);
        verify(ledger).debit("A", 30_000L);
        verify(ledger).credit("B", 30_000L);
        verify(audit).record(result);
    }

    @Test
    void rejectsTransferOverConfiguredLimitBeforeDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.transfer(
                new TransferCommand("A", "B", 600_000L)
            )
        );
        verifyNoInteractions(ledger, audit);
    }
}
```

These two tests protect **logic-level** contracts:

1. If balance is sufficient, the SUT asks to debit/credit the exact accounts and amounts, then constructs the matching receipt.
2. If the amount exceeds the limit **supplied by the test**, the SUT must not touch ledger/audit.

However, they **create no transactions** and **check no `TRANSFER_WRITE` authority**: `service` was created with `new TransferService(...)`; calls go straight to the Java method without passing through a Spring proxy.

The test uses neither `@SpringBootTest` nor `@Autowired`, so `500_000L` is simply a constructor argument. Even if the real config file says `transfer.max-cents: 100000` or the application forgets to register `TransferLimits`, both tests can still PASS.

### When Is `ArgumentCaptor` Helpful?

If `TransferAudit.record(...)` takes a complex object built by the SUT, use a captor to inspect fields:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// After service.transfer(...) finishes successfully:
ArgumentCaptor<TransferReceipt> captor =
    ArgumentCaptor.forClass(TransferReceipt.class);
verify(audit).record(captor.capture());
assertEquals("A", captor.getValue().from());
assertEquals("B", captor.getValue().to());
```

Because `TransferReceipt` is a record with value-based `equals`, `verify(audit).record(expectedReceipt)` is also valid and shorter. A captor does not turn a mock into a **real audit system**.

## 5. Why Does `verify` Not Prove Rollback?

Try triggering an error during the credit step:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

// Body of a test using @Mock ledger, @Mock audit, and the SUT from Section 4.
@Test
void stopsAfterCreditFailure() {
    when(ledger.balanceCents("A")).thenReturn(200_000L);
    doThrow(new IllegalStateException("credit failed"))
        .when(ledger).credit("B", 30_000L);

    assertThrows(
        IllegalStateException.class,
        () -> service.transfer(
            new TransferCommand("A", "B", 30_000L)
        )
    );

    verify(ledger).debit("A", 30_000L);
    verify(ledger).credit("B", 30_000L);
    verifyNoInteractions(audit);
}
```

This snippet is an **illustrative test body** inside `TransferServiceUnitTest`, not a standalone class file. It proves the service calls `debit`, then attempts `credit`, and skips audit when `credit` throws.

**It does not prove the debited money was refunded.** `ledger` is a mock: `debit` changed no database rows, `credit` ran no SQL statements, and no transaction manager participated. `@Transactional` on the service also had zero effect along this direct call path.

### What Does a Real Rollback Test Require?

To prove rollback, an **integration test** must mutate database state **inside a real transaction**, cause the transaction to fail, and inspect stored state **after the transaction ends**:

1. Seed real balances for A and B in a test database.
2. Call the **Spring-managed service through its proxy** with a suitable transaction manager.
3. Cause a failure after the debit operation has executed inside the same transaction.
4. Let the appropriate exception escape the transaction boundary; Spring triggers rollback.
5. Re-read balances from the database at the right observation point, not merely from a cached persistence context.
6. Confirm A and B remain unchanged and partial changes were never committed.

Use a real repository/DB (such as a database Testcontainer or equivalent environment), not `@Mock`, when the goal is proving persistence rollback.

**Watch out for the test's own transaction:** some Spring tests (such as `@DataJpaTest`) wrap each test in a transaction that rolls back at the end by default. That **does not prove the service itself rolls back properly on failure**. When observing real commit/rollback, structure transaction boundaries and subsequent reads so they are not masked by an outer test transaction.

### Rollback Rules Also Have Conditions

In standard Spring transaction configuration, default rollback occurs when a **`RuntimeException` or `Error`** escapes the interceptor; checked exceptions normally do **not** trigger rollback without extra configuration such as `rollbackFor`. If the service catches and swallows the exception, or calls another `@Transactional` method via `this.someMethod()` in standard proxy mode, interceptor behavior may also differ from expectations.

Therefore, "the method has `@Transactional`" is not enough; verify **whether the proxy is called, which transaction manager is used, how exceptions propagate, and what DB state remains afterward**.

## 6. Why Do Mocks Not Prove Spring Security?

Two security layers are easily confused:

- **HTTP/filter security:** `SecurityFilterChain` handles requests, authentication, and authorization at the web layer.
- **Method security:** annotations like `@PreAuthorize` are enforced by interceptors/proxies when the project enables that mechanism, such as `@EnableMethodSecurity`.

When a test calls `new TransferService(...).transfer(...)`, no Spring method-security interceptor is present. Even with `@PreAuthorize("hasAuthority('TRANSFER_WRITE')")` on the method, the direct unit test runs without logging in. **This is not proof that production lets unauthorized users transfer funds**; it is simply a limit of how the test calls the method.

### `@WithMockUser` Does Not Automatically Turn an Object into a Spring Proxy

`@WithMockUser` from `spring-security-test` populates a mock security context in tests integrated with Spring Security Test. However, if the test still calls `new TransferService(...)` instead of a **Spring-managed bean**, `@PreAuthorize` still will not be intercepted.

A proper **method security** test looks like:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class TransferMethodSecurityIT {
    @Autowired TransferService service; // Spring bean/proxy.

    @Test
    @WithMockUser(authorities = "TRANSFER_READ")
    void blocksCallerWithoutWriteAuthority() {
        assertThrows(
            AccessDeniedException.class,
            () -> service.transfer(
                new TransferCommand("A", "B", 30_000L)
            )
        );
    }
}
```

This is an **integration test skeleton**: to run it, the test application must register `AccountLedger`, `TransferAudit`, and `TransferLimits` beans, enable **method security**, and include appropriate Spring configuration. In modern Spring Security, authorization denials for an authenticated user throw exceptions in the `AccessDeniedException` family.

If you forget `@EnableMethodSecurity`, the bean is not proxied, or the test instantiates the service with `new`, this test will fail to verify the intended authorization check. Always check the exact bean and intercepted boundary.

### Testing HTTP Security Is a Separate Test

To verify that unauthenticated requests are blocked at an endpoint, use a Spring MVC test or integration test with an active **`SecurityFilterChain`** (such as `MockMvc` integrated with Spring Security), and assert HTTP `401`/`403` codes matching your application's configuration.

Calling a controller or service method directly **does not prove** the filter chain, CSRF, token authentication, request mapping, or exception translation work. Specific `401` vs. `403` status codes depend on authentication/entry-point configuration and should not be assumed identical across all applications.

## 7. Why Do Mocks Not Prove Spring Configuration?

Look back at `TransferLimits`:

```java
TransferLimits limits = new TransferLimits(500_000L);
TransferService service = new TransferService(ledger, audit, limits);
```

The unit test proves the service uses a value **explicitly passed in**. It does not check:

- Whether the real YAML/property key is spelled `transfer.max-cents`.
- Whether `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties` registered the bean.
- Whether the active profile loads the right `application-*.yml` file.
- Whether overrides from environment variables, CLI flags, or secret providers take effect properly.
- Whether `@ConditionalOnProperty`, `@Profile`, `@Primary`, and `@Qualifier` pick the right bean.

A Spring test verifying binding separately:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;

@SpringBootTest
@TestPropertySource(properties = "transfer.max-cents=500000")
class TransferLimitsBindingIT {
    @Autowired TransferLimits limits;

    @Test
    void bindsTransferLimitFromSpringEnvironment() {
        assertEquals(500_000L, limits.maxCents());
    }
}
```

This test requires a **test application configuration registering `TransferLimits`**. It proves Spring binds properties from the test context, **not production config files** or real deployment profiles automatically. To verify `staging` or `prod` profiles, create a context test loading the corresponding property sources/profiles and assert the bean receives expected values.

### `@Value` Is Also Handled Only by Spring

Example:

```java
@Value("${transfer.max-cents}")
private long maxCents;
```

If the class is instantiated with `new`, Spring does not inject `maxCents`, and the primitive `long` field can remain `0`. Testing that object directly says nothing about `@Value` working inside an `ApplicationContext`. For configuration affecting business logic, constructor injection or an immutable `@ConfigurationProperties` object usually makes both production code and tests clearer.

## 8. Having a Spring Context Still Does Not Guarantee Real Infrastructure Is Tested

In Spring Boot / Spring Framework tests, a bean in the context can be replaced with a Mockito mock. On supported versions, `@MockitoBean` comes from Spring Framework Test; on older Spring Boot versions, `@MockBean` is the equivalent bean replacement mechanism.

```java
// Configuration example when a Spring Test Context is present:
@MockitoBean
AccountLedger ledger;
```

This helps when you want to test the web layer or service wiring without connecting to a real ledger. Yet if **`ledger` is a mock**, a test—even with `@SpringBootTest`, `@Transactional`, and `@Autowired TransferService`—still **does not prove money in the database rolled back**, because debit/credit calls execute no SQL.

| Test Combination | What It Can Protect | Insufficient Evidence For |
|---|---|---|
| Mockito + `new TransferService(...)` | Logic and dependency calls | Framework security/transactions/config |
| Spring context + mock `AccountLedger` | Bean wiring/proxies at observable points, service logic | Database commit/rollback |
| Spring context + service bean + method security enabled | Authorization decision on method interceptor | HTTP filter chain if no request runs |
| Spring context + real repository/DB + transaction manager | Transactions/persistence under test conditions | Other external systems if still mocked |
| MVC test + active Spring Security filters | Routing/status/filters at HTTP layer | Real DB logic if repository is mocked |
| Property binding test with `@TestPropertySource` | Binding inside test context | All production properties/profiles |

Never equate **"a test with Spring annotations"** with **"a test that actually executed every Spring mechanism and production infrastructure."** Trace the actual call path and see which components remain mocks.

## 9. `@Mock`, `@InjectMocks`, `@MockitoBean`: Pick the Right Target

| Tool | Operating Layer | Notes |
|---|---|---|
| `@Mock` | Mockito test instance | Pure mock; does not register a bean in Spring context |
| `Mockito.mock(...)` | Plain Java | Also does not create a Spring bean |
| `@InjectMocks` | Mockito | Attempts to instantiate/inject SUT; **does not** create `@Transactional` or method security proxies |
| `@MockitoBean` | Spring Framework Test with context | Replaces/registers mock bean in context when supported by version |
| `@MockBean` | Spring Boot Test in corresponding versions | Legacy mock bean mechanism; deprecated since Spring Boot 3.4 |
| `@SpringBootTest` | Spring Boot Test | Builds context; **does not** substitute for real-DB integration tests if dependencies stay mocked |

Never put `@Mock` in a JUnit test and assume it replaces a real Spring repository injected into another bean. Conversely, never force `@SpringBootTest` just to test pure Java arithmetic inside a `@Service`.

## 10. Multi-Layered Testing Strategy

A transfer service needs **multiple complementary forms of evidence**:

| Risk | Suitable Test | Key Assertion |
|---|---|---|
| Calculation or validation bug | Unit test with real SUT + mock ledger | Result, exception, exact debit/credit arguments |
| Calling audit even when credit fails | Unit test | `verifyNoInteractions(audit)` on failure branch |
| Rollback fails to undo debit | DB integration test with Spring transactions | Stored balances after failed transaction stay unchanged |
| `@PreAuthorize` fails to block unauthorized caller | Spring method-security test | Unauthorized caller rejected via bean/proxy |
| Endpoint lacks authentication/authorization filters | Web/security test | Appropriate HTTP status and response |
| Transfer limit bound wrongly from YAML/profile | Spring property-binding/context test | Real bean holds expected value under tested profile |
| Message sent even when transaction rolls back | Outbox/after-commit integration/contract test | No message emitted when DB rolls back |

A sensible layout is **many fast unit tests** for logic branches, **targeted Spring slice/context tests** for beans/security/config, and **focused integration tests** for transactions, persistence, or external integrations. There is no need to turn every test into `@SpringBootTest`, nor should mocks be treated as substitutes for integration testing.

### Good Design Reduces Framework Mocking Needs

- Use **constructor injection** instead of field injection for meaningful dependencies.
- Separate pure logic from I/O so it can be tested with simple inputs and outputs.
- Use `Clock`, factories, repository ports, or event publisher ports to isolate non-deterministic sources.
- Verify `@Transactional`, `@PreAuthorize`, and `@Cacheable` at real Spring boundaries when those mechanisms are required.
- Avoid indiscriminate `verifyNoMoreInteractions(...)`; adding a legitimate internal read after refactoring is not necessarily a bug.

## 11. Common Misconceptions

**"`verify(repository).save(...)` PASSES, meaning the database commit succeeded."** No. It only proves the mock received the call. A real repository could violate constraints, lose connection, or roll back its transaction.

**"`@Transactional` is on the method, so a unit test using `new` checks rollback."** No. No Spring proxy or transaction manager participates in that direct call path.

**"The test has `@WithMockUser`, so `new Service()` will automatically enforce `@PreAuthorize`."** No. A mock user/security context does not replace the method-security interceptor.

**"`@SpringBootTest` is enough to prove rollback even when the repository is a mock."** No. Having a transaction manager present does not turn `Mockito.mock` calls into real data mutations.

**"I passed `new TransferLimits(500000)`, so production YAML definitely binds properly."** No. That value was supplied by the test, not the property binder.

**"All logic in `@Service` classes requires booting Spring to test."** No. A unit test calling a real SUT via `new` is ideal for logic independent of Spring infrastructure.

**"Adding integration tests means deleting unit tests."** No. Each layer catches different classes of bugs; combining them gives faster feedback and higher confidence.

## 12. Process for Auditing a Claim in Code Review

When someone writes "This test proves transactions, security, or configuration work," verify step by step:

1. **Identify the exact claim:** rollback after exception, blocked role, bean profile, or property value?
2. **Check how the SUT is instantiated:** `new`, `@InjectMocks`, or an `@Autowired` Spring bean?
3. **Check whether calls go through the right Spring proxy/filters:** method security and transactions usually need interceptors/proxies; HTTP security needs the filter chain.
4. **Identify which dependencies are mocks:** a mock repository cannot prove commit; a mock HTTP client cannot prove real requests reach a service.
5. **Inspect the data source / assertions:** verifying calls, reading DB rows after transaction end, asserting HTTP responses, or checking beans/configs in context?
6. **Check failure paths:** checked vs. unchecked exceptions, rollback rules, whether errors are caught and swallowed?
7. **Check the test environment:** profile, test-wrapping transactions, embedded DB vs. Testcontainers, security config, and shared state.
8. **Keep tests at the right level:** if the requirement is only a pricing branch, skip the context; if it is rollback/security, do not rely solely on mocks.

### Try a Small Mutation

In `TransferService.transfer(...)`, imagine deleting `@Transactional` while keeping the entire Java method body intact. The Mockito tests in Section 4 would **still PASS completely**, because they never ran a transaction proxy or database. Only an integration test checking DB state **after a failure** can catch the lost rollback contract.

Similarly, if `@PreAuthorize` is removed, pure unit tests have no clue the annotation vanished; a method-security test calling the bean through its interceptor is the right check. This is a clear illustration of the **evidence limits of mocks**, not a reason to abandon unit tests.

## 13. Knowledge Self-Check

**Question 1.** What does `verify(accountLedger).debit("A", 30000L)` prove if `accountLedger` is a Mockito mock?

**Answer:** It only proves the SUT called the mock with matching arguments. It does not prove the database actually debited money, committed, or rolled back.

**Question 2.** Why does `new TransferService(...).transfer(...)` fail to check `@PreAuthorize` even when the annotation is present?

**Answer:** A direct call bypasses the Spring method-security interceptor/proxy. Checking permissions requires a Spring-managed bean with method security actually enabled.

**Question 3.** Does a `@SpringBootTest` with `@MockitoBean AccountLedger` prove DB rollback for the ledger?

**Answer:** No, because the ledger is a mock and writes to no real DB. You need a real repository/ledger, an appropriate transaction manager, and post-failure data inspection.

**Question 4.** What does a unit test passing `new TransferLimits(500_000L)` protect?

**Answer:** It protects the service's logic against the passed limit. It does not verify `@ConfigurationProperties` binding from YAML or profiles.

**Question 5.** Does `@Transactional` roll back by default for all checked exceptions?

**Answer:** No. Under standard Spring transaction rules, `RuntimeException` and `Error` trigger rollback by default; checked exceptions normally require explicit rollback configuration if business rules demand it.

**Question 6.** To test that a user lacking `TRANSFER_WRITE` authority is blocked at the method level, what conditions must a test satisfy?

**Answer:** A Spring context with method security enabled, invocation through the real bean/proxy, a mock security context lacking the authority, and an assertion for the access-denied exception. An SUT created with `new` is insufficient.

**Question 7.** Why does closing a transaction cleanly not guarantee that an email sent before commit gets "rolled back"?

**Answer:** Emails/message brokers are side effects outside a standard database transaction. DB rollback does not retract external messages; post-commit dispatch or a transactional outbox is needed when consistency is required.

### Key Takeaways

- **Mocks verify logic and interactions with test doubles**, not that real infrastructure executed operations.
- Testing `@Transactional` rollback requires **proxies/transaction managers and real data** observed before and after the transaction.
- `@PreAuthorize` requires a **method-security interceptor**; HTTP authorization requires a **filter chain**. Calling `new Service()` tests neither.
- Manually passing properties into constructors **does not prove Spring binds configuration properly**; context tests with matching property sources/profiles are required.
- `@SpringBootTest` is only as realistic as the real components it runs: if repositories remain mocked, the test does not prove DB commit/rollback.
- Combine **fast unit tests** with **targeted Spring context/security/DB integration tests**, keeping the SUT real and verifying just enough interactions so tests remain resilient to refactoring.
