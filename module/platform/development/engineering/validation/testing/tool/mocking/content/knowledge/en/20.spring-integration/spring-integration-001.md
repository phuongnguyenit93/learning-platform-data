# Unit Testing Without Starting a Spring Context

## Learning Objectives

A Java class annotated with `@Service` does not necessarily require starting the entire Spring ApplicationContext to test the logic inside it. If that class receives its dependencies through its constructor, we can instantiate the **real SUT** with `new`, replace external dependencies with mocks or fakes, and use JUnit 5 to check the result. This is **pure Java unit testing combined with Mockito**, which differs from Spring integration testing.

In the **Spring Integration** chapter of the test doubles and Mockito practice module, this lesson helps you:

- Distinguish between **unit tests without starting a Spring Context**, **Spring slice tests**, and **integration tests**.
- Use `@ExtendWith(MockitoExtension.class)`, `@Mock`, and constructor injection to test a `@Service` like a plain Java object.
- Know when to use `@InjectMocks` and when explicit SUT instantiation is better.
- Distinguish Mockito's `@Mock` from mechanisms that replace beans in the **Spring Test Context**, such as `@MockitoBean` or `@MockBean` in corresponding projects.
- Write stubbing, assertions, `verify`, and `ArgumentCaptor` checks that are strict enough to catch business bugs without depending on implementation details.
- Clearly understand the **limitations**: pure unit tests do not verify Spring's actual dependency injection, transactions, proxies/AOP, web security, or HTTP mapping.
- Decide which behaviors need to be tested separately with Spring slice tests or integration tests.

## 1. Why Shouldn't You Use `@SpringBootTest` for Every Test?

`@SpringBootTest` asks Spring Boot to build an ApplicationContext for testing. This is a valuable choice when you need to verify **how beans are wired together**, application configuration, proxies, or infrastructure. However, if the goal is only to check a pricing method, validation logic, or the decision to call a repository, building the context can increase startup time, add dependencies on external configuration, and make failures harder to isolate.

Let us distinguish three common levels:

| Level | Configuration Example | What Is Actually Tested | Has Spring ApplicationContext? |
|---|---|---|---|
| **Pure Java unit test** | JUnit 5 + `MockitoExtension` | One real service, dependencies are mocks/fakes | **No** |
| **Spring slice test** | Targeted `@WebMvcTest`, `@DataJpaTest` | One framework slice such as MVC or JPA | **Yes**, with limited configuration |
| **Spring integration test** | `@SpringBootTest` | Wiring, config, proxies, and combined components | **Yes** |

`@WebMvcTest` is not a "context-free unit test": it still builds a partial Spring context. `MockMvc` can be used with a standalone setup without a context in some cases, but that is a web-layer testing strategy different from calling a service method directly.

**Rule for choosing the level:** start only the exact amount of infrastructure needed to protect the behavior under test. If you need to verify that a Spring annotation actually takes effect, do not use a pure unit test to draw that conclusion.

## 2. `@Service` Does Not Remove a Class's Ability to Be Created with `new`

A Spring stereotype annotation such as `@Service` marks a class so the framework can discover and manage the bean in a Spring environment. Yet the class itself is still Java:

```java
import org.springframework.stereotype.Service;

@Service
final class GreetingService {
    String greeting(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        return "Hello, " + name.trim();
    }
}
```

Test **without Spring**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class GreetingServiceTest {
    private final GreetingService service = new GreetingService();

    @Test
    void greetsWithTrimmedName() {
        assertEquals("Hello, An", service.greeting(" An "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.greeting(" ")
        );
    }
}
```

There is no `@SpringBootTest`, `@Autowired`, `@Mock`, or `MockitoExtension` because this class has no dependencies to isolate yet. Testing without a context is **on target**: checking the logic of `GreetingService`.

> `@Service` does not automatically turn a method into a "Spring test method." A unit test calls the real object directly and observes its Java behavior; Spring features that rely on container/proxy mechanisms are not activated solely by an annotation.

## 3. Constructor Injection Creates an Easily Testable Seam

When a service needs to access data or send notifications, its dependencies should be made explicit through the constructor:

```mermaid
flowchart LR
    T["JUnit 5 + Mockito"] --> S["CheckoutService (real SUT)"]
    T --> P["PriceCatalog mock"]
    T --> R["OrderRepository mock"]
    T --> E["ReceiptSender mock"]
    S --> P
    S --> R
    S --> E
```

**In production:** Spring can pass real beans through the constructor. **In unit tests:** we pass mocks created by Mockito. The same constructor serves both environments, with no need to declare an `ApplicationContext` in the test.

This also explains why **field injection** makes unit testing harder:

```java
// Writing dependencies in a way that hides them from the constructor:
@Autowired
private PriceCatalog catalog;
```

When using `new CheckoutService()` without Spring, the `@Autowired` field is **not assigned automatically**. The test may encounter a `NullPointerException`. Constructor injection avoids the need for reflection, test-only setters, or accidentally creating an SUT with `null` dependencies.

For a class with a **single suitable constructor**, modern Spring can automatically use that constructor to inject dependencies without needing `@Autowired` on the constructor. In unit tests, the constructor is still called directly like ordinary Java.

## 4. Complete Example: Placing an Order and Sending a Receipt

We test a `CheckoutService` that accepts three dependencies:

- `PriceCatalog`: looks up the unit price of a SKU.
- `OrderRepository`: saves the order placement request.
- `ReceiptSender`: sends a receipt through an external system.

Business requirements:

1. Input must have a non-blank SKU/email and a positive quantity.
2. The service must trim leading and trailing whitespace from SKU and email.
3. The service looks up the price; an invalid price must stop the operation before saving or sending.
4. The service creates the right `OrderToSave`, saves it via the repository, sends the receipt, and returns `SavedOrder`.

### 4.1. Application Code (Java 17+)

```java
import java.util.Objects;
import org.springframework.stereotype.Service;

record PurchaseRequest(String sku, int quantity, String email) {}
record OrderToSave(String sku, int quantity, long totalCents, String email) {}
record SavedOrder(String id, String sku, long totalCents) {}

interface PriceCatalog {
    long unitPriceCents(String sku);
}

interface OrderRepository {
    SavedOrder save(OrderToSave order);
}

interface ReceiptSender {
    void send(String email, SavedOrder order);
}

@Service
final class CheckoutService {
    private final PriceCatalog catalog;
    private final OrderRepository orders;
    private final ReceiptSender receipts;

    CheckoutService(
            PriceCatalog catalog,
            OrderRepository orders,
            ReceiptSender receipts) {
        this.catalog = Objects.requireNonNull(catalog);
        this.orders = Objects.requireNonNull(orders);
        this.receipts = Objects.requireNonNull(receipts);
    }

    SavedOrder checkout(PurchaseRequest request) {
        if (request == null
                || request.sku() == null || request.sku().isBlank()
                || request.email() == null || request.email().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid purchase request");
        }

        String sku = request.sku().trim();
        String email = request.email().trim();
        long price = catalog.unitPriceCents(sku);

        if (price <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        long total = Math.multiplyExact(price, request.quantity());
        OrderToSave draft = new OrderToSave(
            sku, request.quantity(), total, email
        );

        SavedOrder saved = orders.save(draft);
        receipts.send(email, saved);
        return saved;
    }
}
```

Spring can instantiate a `CheckoutService` bean when the application runs. However, in the following unit test, no dependency is retrieved from a Spring container. The only condition is that **the test can call the constructor** and supply suitable instances.

### 4.2. Unit Test Using JUnit Jupiter and Mockito

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PriceCatalog catalog;
    @Mock OrderRepository orders;
    @Mock ReceiptSender receipts;
    @Captor ArgumentCaptor<OrderToSave> draftCaptor;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(catalog, orders, receipts);
    }

    @Test
    void savesNormalizedDraftAndSendsReceipt() {
        // Given
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        SavedOrder saved = new SavedOrder("ORD-101", "SKU-7", 5_000L);
        when(orders.save(any(OrderToSave.class))).thenReturn(saved);

        // When
        SavedOrder actual = service.checkout(
            new PurchaseRequest(" SKU-7 ", 2, " an@example.com ")
        );

        // Then: result returned from the service.
        assertSame(saved, actual);

        // Then: data sent to the repository must be normalized.
        verify(orders).save(draftCaptor.capture());
        assertEquals(
            new OrderToSave("SKU-7", 2, 5_000L, "an@example.com"),
            draftCaptor.getValue()
        );

        // Then: receipt-sending side effect uses the exact information.
        verify(receipts).send("an@example.com", saved);
    }

    @Test
    void rejectsInvalidInputWithoutCallingDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(
                new PurchaseRequest(" ", 2, "an@example.com")
            )
        );
        verifyNoInteractions(catalog, orders, receipts);
    }

    @Test
    void doesNotSaveOrSendReceiptWhenPriceIsUnavailable() {
        when(catalog.unitPriceCents("SKU-7")).thenReturn(0L);

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.checkout(
                new PurchaseRequest("SKU-7", 2, "an@example.com")
            )
        );

        assertEquals("Price unavailable", error.getMessage());
        verifyNoInteractions(orders, receipts);
    }
}
```

Here:

- `MockitoExtension` initializes `@Mock` and `@Captor`; it **does not start Spring**.
- `@BeforeEach` only constructs the SUT and does not stub shared scenarios. Each test declares the fake results it needs.
- `CheckoutService` is the real object. The `when(...)` statements only control dependency responses.
- `ArgumentCaptor` inspects the object created by the SUT; `verify(receipts)` checks the contract's side effect.
- The validation test and invalid-price test protect the path where **nothing may be saved or sent**.

### 4.3. Why Not Mock `CheckoutService` Too?

Counterproductive example:

```java
CheckoutService service = org.mockito.Mockito.mock(CheckoutService.class);
when(service.checkout(any(PurchaseRequest.class))).thenReturn(saved);
```

If `service` is a mock, the validation logic, `trim()`, price calculation, and receipt-sending decision do not run. Checking `assertEquals(saved, service.checkout(...))` only confirms the stub written by the test itself. It **is not a unit test for the service's logic**.

When using test doubles, replace dependencies at the **boundary**, such as repositories, HTTP clients, and message publishers; the SUT under test must run for real.

## 5. How Does `@Mock` Differ from `@MockitoBean` / `@MockBean`?

This is a common point of confusion when bringing Mockito into a Spring Boot project:

| Annotation / Creation Way | Ecosystem | What Does It Create or Replace? | Requires Spring Test Context? |
|---|---|---|---|
| `@Mock` | Mockito | A field/parameter managed by Mockito | **No**, if using `MockitoExtension` or manual initialization |
| `Mockito.mock(Type.class)` | Mockito | A plain Java mock instance | **No** |
| `@InjectMocks` | Mockito | Attempts to create the SUT and inject mocks/spies | **No**; not a DI container |
| `@MockitoBean` | Newer Spring Framework Test | Overrides/registers a mock bean in **Spring Test ApplicationContext** | **Yes** |
| `@MockBean` | Older Spring Boot Test | Replaces/registers a bean with a Mockito mock in the Spring context | **Yes** |

`@MockitoBean` is provided starting in **Spring Framework 6.2** (commonly appearing with Spring Boot 3.4 and above); `@MockBean` belongs to the Spring Boot Test API widely used in earlier versions and has been marked deprecated in Spring Boot 3.4. Choose the annotation based on the **actual Spring version of the project**, rather than mechanically replacing names in code.

Two things to remember:

1. In a **test without a Spring Context**, `@Mock PriceCatalog catalog` works via Mockito/JUnit; it does not create or replace any bean in a container.
2. In a **test with a Spring Context**, `@MockitoBean` or `@MockBean` is used when you need to replace a bean that other beans in the context are injecting. A standalone `@Mock` field does not automatically replace the `PriceCatalog` bean present in the ApplicationContext.

Do not add `@SpringBootTest` just to use `@MockitoBean` for a simple service with constructor injection. That turns a unit test into a context-based test without adding needed evidence about the service's logic.

## 6. `@InjectMocks`: Convenient, But Not Required

Mockito also supports:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceWithInjectMocksTest {
    @Mock PriceCatalog catalog;
    @Mock OrderRepository orders;
    @Mock ReceiptSender receipts;

    @InjectMocks CheckoutService service;

    // @Test: uses the service that Mockito attempted to instantiate/inject.
}
```

`@InjectMocks` is Mockito's **limited injection feature**, which typically tries constructors first and then other suitable strategies. It does not initialize a Spring ApplicationContext, nor does it resolve bean qualifiers, profiles, properties, lifecycle callbacks, or AOP like Spring does. Depending on the class structure, some dependencies may not be injected as the test author expects.

For a service with only three dependencies, a clearer approach is usually:

```java
@BeforeEach
void setUp() {
    service = new CheckoutService(catalog, orders, receipts);
}
```

Explicit instantiation lets the compiler catch errors when the constructor changes, allows readers to immediately see which objects are passed into the SUT, and reduces the risk of misconfiguration. `@InjectMocks` can still be used in suitable projects, but it is not a sign of a more "Spring-integrated" test.

## 7. What Is **Not** Verified When Skipping the Spring Context?

A Java object created with `new` does not go through a Spring bean factory and does not have container-managed mechanisms applied that depend on the bean lifecycle or proxies.

| Feature | Does a Unit Test Calling the Service Directly Verify Spring's Effect? | How Should It Be Tested If Part of the Contract? |
|---|---|---|
| Formulas, conditional branches, validation **written inside the method** | **Yes** | Pure unit test |
| Constructor accepts the passed dependency types | **Yes**, at the Java level | Pure unit test |
| Bean scanning, `@Qualifier`, `@Primary`, wiring configuration | **No** | Spring context/integration test |
| `@Value`, `@ConfigurationProperties`, profiles | **Not automatically bound/injected** | Configuration test or context test |
| Transactions via `@Transactional` | **No transaction proxy just from the annotation** | Test with appropriate Spring transaction infrastructure/DB |
| Caching via `@Cacheable` | **No caching interceptor just from the annotation** | Spring test with cache proxy |
| `@Async`, `@Retryable`, and aspects | **No corresponding AOP proxy** | Framework wiring/proxy test when needed |
| Method security `@PreAuthorize`, `@PostAuthorize` | **Not enforced just from the annotation** | Security-aware Spring test |
| MVC routing, request body binding, controller advice | **No** | `@WebMvcTest` or integration test |
| SQL mapping, transaction rollback, repository queries | **No** if the repository is a mock | `@DataJpaTest`, database integration test |

**Important warning about `@Transactional`:** if a method only has `@Transactional` and is not called through a Spring proxy, a pure unit test has no basis to conclude that rollback took place. Similarly, the fact that `@PreAuthorize` does not block a direct call does not prove that production security is broken. These two behaviors must be evaluated at a test level with the appropriate Spring infrastructure.

If a service uses `@Value` field injection, calling `new` will not set the property value automatically. Consider turning business-meaningful configuration parameters into constructor arguments or an immutable configuration object and passing explicit values in unit tests.

## 8. When Should You Add a Spring Test?

Pure unit tests and Spring integration tests **complement** each other rather than exclude each other. After protecting service logic with unit tests, you can write a few framework-level tests for the remaining risks.

A sensible plan:

| Practical Question | Appropriate Test Level |
|---|---|
| Does the service calculate the amount correctly after normalizing SKU/email? | Mockito + JUnit 5, no Spring Context |
| If the repository throws an error, does the service stop sending the receipt? | Unit test mocking repository + receipt port |
| Does Spring inject the right `PriceCatalog` implementation per profile? | Context/integration test |
| Does `@Transactional` roll back when the real repository throws an error? | Spring integration test with transaction/DB |
| Does the HTTP endpoint return the right status, JSON, and validation errors? | Spring MVC slice/integration test |
| Does the security configuration block unauthenticated users? | Spring Security test with appropriate context/filters |
| Do real JPA queries save and read data accurately? | `@DataJpaTest` or database integration test |

For a multi-layered system, do not write a single `@SpringBootTest` to replace all unit tests. Context tests often have many failure sources (bean config, data, DB, AOP, profiles), making it hard to pinpoint the cause if service logic is wrong. Conversely, unit tests that mock repositories do not prove that real persistence works.

## 9. Strict Stubbing and the Limits of Shared Setup

When running with modern `MockitoExtension`, strict stubbing helps flag unused configurations. If too many stubs are placed in `@BeforeEach`, a validation test can fail with `UnnecessaryStubbingException` after its assertion has already PASSED:

```java
@BeforeEach
void setUp() {
    service = new CheckoutService(catalog, orders, receipts);

    // Poor fixture organization: validation tests will not use this stub.
    when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
}
```

When calling `service.checkout(new PurchaseRequest(" ", 2, "a@b.com"))`, the service throws `IllegalArgumentException` before querying the price. The stub in `@BeforeEach` is redundant.

**Best fix:** only create the SUT in `@BeforeEach`; move `when(...)` into the test that actually needs the price. Do not put `lenient()` on the entire class to hide unused configurations.

In addition, avoid overly broad stubbing for arguments that belong to the contract:

```java
// May hide a bug if the SUT sends the wrong SKU.
when(catalog.unitPriceCents(anyString())).thenReturn(2_500L);

// When SKU-7 is required, an exact stub catches bugs more easily.
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
```

Stubbing is not proof that a test is right. A successful test needs to **assert the value returned by the SUT** and **verify data at the boundary** when that data is a business requirement. Checking every internal method can make tests brittle across every refactor.

## 10. No Need for Mocks/Fakes If a Dependency Is a Pure Function

Choose test doubles based on the nature of the dependency:

- A `Money` record, DTO, or immutable value object: usually use the **real object**.
- A pure formatter or calculator: usually run the **real logic** and assert the result.
- An HTTP client, DB repository, or SMTP sender: usually use a **mock** or **fake** in service unit tests.
- A clock, ID generator, or random generator: inject `Clock`, `Supplier`, or a suitable interface for deterministic tests instead of mocking static system APIs.

Example test without `MockitoExtension` if we use a hand-written fake:

```java
final class FakePriceCatalog implements PriceCatalog {
    @Override
    public long unitPriceCents(String sku) {
        return "SKU-7".equals(sku) ? 2_500L : 0L;
    }
}
```

A fake has real yet simple rules, suitable when many tests need shared deterministic behavior and using mocks makes setup too verbose. However, a fake can also drift from the real contract of a repository/client, so it does not replace integration testing.

**Spy** is another option: it calls real methods by default. Do not spy on a Spring service just to avoid identifying dependencies. If real code has I/O or depends on proxies/AOP, a spy can trigger unintended side effects even during the stubbing phase. Constructor injection and mocking at the right boundaries are usually clearer.

## 11. Testing Errors, Negative Verification, and Just-Enough `ArgumentCaptor`

Effective unit tests do more than check the happy path. With `CheckoutService`, three key observations are:

1. **Result:** Does the returned `SavedOrder` match the object/value supplied by the repository?
2. **Meaningful interaction:** Does `OrderToSave` have the right SKU, quantity, total amount, and email?
3. **No wrong side effects:** Does invalid input or a missing price make the service avoid saving/sending?

`ArgumentCaptor<OrderToSave>` in the happy-path test supports (2) because the object is constructed inside the SUT. By contrast, the validation test needs no captor: there is no call to capture; `verifyNoInteractions` expresses the requirement better.

Do not use `verifyNoMoreInteractions(catalog, orders, receipts)` in every test just to "keep things clean." If reading an extra piece of information does not break business logic, banning all new interactions can turn tests red after a valid refactor. Only verify **invocation count** or **order** when they are part of the contract—for instance, never sending two receipts or never sending before saving succeeds.

### Try a Manual Mutation

In `CheckoutService.checkout(...)`, temporarily change:

```diff
- String sku = request.sku().trim();
+ String sku = request.sku();
```

The `savesNormalizedDraftAndSendsReceipt` test must FAIL because the price stub for `"SKU-7"` does not match `" SKU-7 "`, or because the assertion on `OrderToSave` fails. This is a sign that the test protects the normalization requirement rather than merely accepting default mock return values. Afterward, **restore the correct code**.

## 12. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `NullPointerException` on an `@Autowired` dependency | SUT was created with `new`, so Spring did not inject the field | Use constructor injection and pass mocks explicitly |
| `@Mock` field in test is still `null` | Missing `MockitoExtension` or equivalent Mockito initialization | Add the extension or initialize manually with `Mockito.mock` |
| Test only has `@MockBean`/`@MockitoBean` but no Spring context | Using an annotation meant for Spring Test Context | Use `@Mock` and instantiate the SUT directly |
| Test passes even though `@Transactional` code does not roll back | Unit test does not run a transaction proxy | Add a Spring integration test with an appropriate DB |
| `UnnecessaryStubbingException` | Stub in `@BeforeEach` is not used by every test | Move the stub into the test that needs it |
| SUT unexpectedly returns `null`/`0` | Mock is not stubbed with the matching signature/arguments | Check stubbing and matchers against the contract |
| `@InjectMocks` creates service but a dependency is still `null` | Insufficient inference/injection or unexpected constructor | Instantiate the SUT explicitly |
| Test fails due to missing Spring bean | Accidentally running a context-based test or using a Spring test annotation | Choose the right test level; pure tests only use Mockito + `new` |
| Unit test PASSES but HTTP endpoint is wrong | Service logic is protected, HTTP mapping is untested | Add an MVC slice/integration test |
| Test must stub a dozen internal helpers | Design has too many dependencies, verification is overly tight | Split responsibilities, pick boundaries to mock, and assert outputs |

## 13. Checklist for Implementing Unit Tests Without Spring Context

1. Identify the **SUT and specific behavior** to test: output, exception, or meaningful side effect.
2. Put external dependencies in the **constructor**; avoid `@Autowired` field injection if you want easily isolated tests.
3. Use `@ExtendWith(MockitoExtension.class)` with `@Mock`/`@Captor`, or manual `Mockito.mock` if the test is very small.
4. Instantiate the **real SUT** with `new`; do not add `@SpringBootTest` and do not wait for Spring to inject beans.
5. Stub only the responses the scenario needs; avoid sprawling setup in `@BeforeEach`.
6. Call the real method, assert results, and verify just enough business interactions.
7. Also test negative cases: invalid input, dependency failures, no side effects emitted.
8. Do not use unit test results to claim that transactions, security, proxies, HTTP mapping, or the real DB are working.
9. Supplement with **context-based Spring tests** at framework boundaries that need protection, instead of booting the whole application for every small calculation.

## 14. Knowledge Self-Check

**Question 1.** A class has `@Service` and constructor `CheckoutService(PriceCatalog, OrderRepository, ReceiptSender)`. Do you need `@SpringBootTest` to check how `total` is calculated?

**Answer:** No. Create mocks for the three dependencies, call `new CheckoutService(...)`, invoke the real method, and assert the result. `@Service` does not force unit tests to use a Spring Context.

**Question 2.** How do `@Mock` and `@MockitoBean` differ?

**Answer:** `@Mock` is a mock managed by Mockito and does not require a Spring context. `@MockitoBean` is a Spring Test mechanism to replace or register a mock bean inside a Spring Test ApplicationContext; it is unnecessary for pure unit tests.

**Question 3.** Does a unit test instantiating a service with `new` prove that `@Transactional` rolls back properly?

**Answer:** No. Spring's transaction proxy/infrastructure does not appear automatically when calling an object created with `new`. An appropriate Spring integration test is needed.

**Question 4.** Why should constructor injection be preferred over `@Autowired` field injection in a service that needs unit testing?

**Answer:** Constructors make dependencies explicit and allow passing mocks directly. `@Autowired` fields are not processed by the container when creating an object manually with `new`.

**Question 5.** Does `@InjectMocks` start the Spring container?

**Answer:** No. It is a Mockito feature that attempts to instantiate and inject mocks/spies into the SUT. It does not replace Spring's wiring rules or proxies.

**Question 6.** Does a unit test verifying that `orders.save(...)` was called with the right argument need to run a database?

**Answer:** No. Use a mock repository and `ArgumentCaptor`/verification to inspect the passed data. However, real persistence must be tested separately if mappings, queries, or transactions are requirements.

**Question 7.** If a test verifies that Spring Security blocks unauthenticated requests, are pure JUnit 5 + Mockito sufficient?

**Answer:** No, if the requirement is to verify Spring's actual security filters/proxies or method security. A Spring Security test with appropriate framework configuration is needed.

### Key Takeaways

- **Unit testing a Spring `@Service` does not necessarily require starting a Spring Context**: `@Service` is still a Java class and can be instantiated with `new`.
- `MockitoExtension` initializes `@Mock`/`@Captor`; **it does not create Spring beans** and does not run AOP/transactions/security automatically.
- Use **constructor injection** to build a real SUT, mock dependencies with side effects, and check results/arguments at the boundary.
- `@Mock` serves pure unit tests; `@MockitoBean`/`@MockBean` serve bean replacement in a **Spring Test Context** depending on the version.
- Do not use pure unit tests to conclude that wiring, `@Transactional`, `@Cacheable`, method security, or HTTP mapping work.
- Choose the **smallest test level that protects the requirement**, combined with targeted Spring slice/integration tests at framework boundaries that truly need verification.
