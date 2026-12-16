# Distinguishing Objects Created by @InjectMocks from Mocks

> **Chapter:** Mock Creation. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. In Java unit tests, Mockito helps isolate dependencies with test doubles, configure responses via stubbing, match arguments, and verify interactions with `verify` or `ArgumentCaptor`. To use the tool properly, you must first distinguish **a real object whose assembly Mockito assists with `@InjectMocks`** from **a fake object created by `@Mock`**.

## 1. Understand Correctly in One Sentence

**`@Mock` creates a mock; `@InjectMocks` attempts to create or prepare a real object and then pass the mocks/spies declared in the test into that object's dependencies.**

Example:

```java
@Mock
PaymentGateway gateway;           // Mockito mock: default behavior is simulated.

@Mock
ReceiptRepository repository;    // Mockito mock: default behavior is simulated.

@InjectMocks
CheckoutService checkoutService; // Real SUT: business methods execute for real.
```

In the snippet above, `checkoutService` **does not become a mock** merely because the word `Mocks` appears in the annotation name. `@InjectMocks` is understood as *inject mocks into this object*: the destination receiving mock dependencies, not a place creating another mock.

This relates directly to how tests are written:

- **Arrange:** stub a dependency, e.g. `when(gateway.charge(...)).thenReturn(...)`.
- **Act:** call a **real method** on `checkoutService`.
- **Assert:** assert the real outcome of the service.
- **Verify when needed:** check commands sent to dependencies like `verify(repository).save(...)` if that interaction is a business requirement.

Do not try to stub `checkoutService` as if it were a mock, or call `verify(checkoutService)` when the service has not been turned into a spy/mock via a separate mechanism.

## 2. Comparison Table: @Mock, @InjectMocks, and @Spy

| Criterion | `@Mock` | `@InjectMocks` | `@Spy` |
| --- | --- | --- | --- |
| Annotated target | Collaborator replaced by a mock | **Object under test (SUT)**, typically a real class | Object being watched / partially intercepted |
| Typical result | Mockito creates a mock object | Mockito tries to instantiate the real SUT or use an existing instance and inject matching mocks/spies | Mockito creates a spy over the specified object/class |
| When a method is called | By default returns default values or stubbed results; does not run real collaborator logic | **Executes real code** of the SUT | By default may call real methods |
| Use `when(...).thenReturn(...)`? | Yes, to stub calls | Not used to stub the SUT itself normally | Possible, though `when(spy.method())` may invoke the real method during setup |
| Use `verify(...)` on that object? | Yes | No, because a normal SUT is not a Mockito mock | Yes |
| Automatically creates entire dependency graph? | No | **No**; only attempts to inject existing mocks/spies per Mockito rules | No |
| Role in tests | Control outputs/interactions at boundaries | Execute the behavior under protection | When real collaborator behavior is needed with partial control |

For instance, when wanting to test whether `CheckoutService.checkout` saves the right receipt, call the real service and then `verify(repository)`. If you replace `CheckoutService` itself with a mock, an unstubbed `checkout` call will not run the algorithm under test; the test easily ends up only proving that **the mock returned the exact data the test configured**.

`@InjectMocks` is also **not a Spring annotation** like `@Autowired` and does not start a Spring application context. Mockito performs certain dependency injection strategies for unit testing; it does not replace a full dependency injection container.

## 3. Visualizing the Initialization Flow in JUnit Jupiter

```mermaid
flowchart TD
    A[JUnit Jupiter runs test] --> B[MockitoExtension processes annotations]
    B --> C["@Mock PaymentGateway: mock"]
    B --> D["@Mock ReceiptRepository: mock"]
    C --> E["@InjectMocks CheckoutService: real SUT"]
    D --> E
    E --> F["Call checkout(...): executes real logic"]
    F --> G["Calls dependencies: receives stubbed responses / records interactions"]
    G --> H["assertEquals(...) and verify(repository) when needed"]
```

In JUnit Jupiter, the common way is to enable `MockitoExtension`:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    // @Mock, @InjectMocks fields...
}
```

The extension prepares Mockito annotations according to the test lifecycle. Without an initialization mechanism, `@Mock` and `@InjectMocks` fields may remain `null` when accessed, even though they carry the annotations. Another option in JUnit Jupiter is calling `MockitoAnnotations.openMocks(this)` in setup and closing the `AutoCloseable` at the right time; **do not use both** when the extension already handles initialization.

When writing new tests, you can also avoid `@InjectMocks` altogether: declare `@Mock` for dependencies and create the SUT manually with `new CheckoutService(gateway, repository)`. Both approaches test real code.

## 4. Complete Java Example: Real Object Receiving Two Mocks

Suppose a checkout service needs a payment gateway and a receipt repository. Place the following example in `src/main/java/training/mockcreation/CheckoutService.java`; package-private types are declared in the same file to keep the exercise concise. The example uses Java 17 or higher (because of `record`).

```java
package training.mockcreation;

import java.util.Objects;

record Order(String id, long amountInCents) {
    Order {
        if (id == null || id.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("invalid order");
        }
    }
}

record Receipt(String orderId, String transactionId) {}

interface PaymentGateway {
    String charge(Order order);
}

interface ReceiptRepository {
    void save(Receipt receipt);
}

public final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptRepository repository;

    public CheckoutService(PaymentGateway gateway, ReceiptRepository repository) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");

        // This is real logic, not replaced with a fake call by @InjectMocks.
        String transactionId = gateway.charge(order);
        Receipt receipt = new Receipt(order.id(), transactionId);
        repository.save(receipt);
        return receipt;
    }
}
```

`CheckoutService` does not instantiate `HttpPaymentGateway` or `JdbcReceiptRepository` itself. The two interfaces act as *seams* where tests supply mocks; in production, a composition root or DI container supplies real implementations.

### 4.1. Test with @InjectMocks

Place the test in `src/test/java/training/mockcreation/CheckoutServiceTest.java`:

```java
package training.mockcreation;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.Mockito;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptRepository repository;

    @InjectMocks
    CheckoutService sut;

    @Test
    void checkoutThanhCongTraVaLuuBienNhan() {
        // Arrange: configure fake dependencies, DO NOT stub SUT.
        Order order = new Order("O-1", 90_000);
        when(gateway.charge(order)).thenReturn("TX-101");

        // Act: run the REAL method of CheckoutService.
        Receipt actual = sut.checkout(order);

        // Assert: check the business outcome.
        Receipt expected = new Receipt("O-1", "TX-101");
        assertEquals(expected, actual);

        // Verify: saving the receipt is a business requirement.
        verify(repository).save(expected);
    }

    @Test
    void coThePhanBietSutThatVaMockTaiRuntime() {
        assertFalse(Mockito.mockingDetails(sut).isMock());
        assertTrue(Mockito.mockingDetails(gateway).isMock());
        assertTrue(Mockito.mockingDetails(repository).isMock());
    }

    @Test
    void donHangNullKhongDuocChamToiDependency() {
        assertThrows(NullPointerException.class, () -> sut.checkout(null));
        verifyNoInteractions(gateway, repository);
    }
}
```

Look at the evidence:

1. Calling `sut.checkout(order)` enters the body of `CheckoutService.checkout`, so the resulting `Receipt` is constructed by real code.
2. `when(gateway.charge(order)).thenReturn("TX-101")` only substitutes the result received from the collaborator, without replacing the SUT's computation logic.
3. `verify(repository).save(expected)` is justified because of the requirement "when payment succeeds, save the right receipt."
4. `Mockito.mockingDetails(sut).isMock()` returns `false` in this example; conversely, the `@Mock` fields are genuinely Mockito mocks.
5. The `null` test confirms the SUT rejects the input before interacting with any collaborator. It needs no stubbing.

There is no need to add `verify(gateway).charge(order)` just because you can: if the test already confirms the result and saving is the contract, an extra verify command can merely couple the test to implementation details. Only verify call counts or ordering when they genuinely belong to business rules.

### 4.2. Same Test When Instantiating the SUT Manually

`@InjectMocks` is mainly an assembly helper. You can drop the annotation and write explicitly as follows; the dependencies are still mocks:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceExplicitTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptRepository repository;

    @Test
    void checkoutThanhCong() {
        CheckoutService sut = new CheckoutService(gateway, repository);
        Order order = new Order("O-2", 50_000);
        when(gateway.charge(order)).thenReturn("TX-202");

        Receipt receipt = sut.checkout(order);

        assertEquals(new Receipt("O-2", "TX-202"), receipt);
        verify(repository).save(receipt);
    }
}
```

This test snippet sits in the same package with similar JUnit/Mockito imports as the `CheckoutServiceTest` example. The advantage of calling `new` manually is that **every required dependency is visible right where the SUT is created**; constructor signature changes will cause the test not to compile, helping surface changes needed in the fixture. `@InjectMocks` makes tests shorter when assembly is simple; it is not automatically better in every project.

## 5. How Does Mockito Execute @InjectMocks?

`@InjectMocks` attempts to instantiate or assemble the annotated object using the mocks/spies **already present in the test**. Mockito follows dependency injection strategies in priority order; it does not scan the application or automatically create all missing dependencies.

| Strategy | Idea | Things to note |
| --- | --- | --- |
| **Constructor injection** | Tries a suitable constructor, prioritizing the one with the most parameters; picks corresponding mocks to pass in | If a matching mock is not found for a reference parameter, `null` may be passed; if object creation succeeds, Mockito does not continue trying other strategies just to "fill all" fields. |
| **Setter/property injection** | When applicable, finds setters for dependencies and injects mocks/spies by data type, potentially disambiguating by name | Only useful for objects with corresponding setters; does not guarantee injecting every field. |
| **Field injection** | When applicable, injects into instance fields by data type and name | Does not inject `static` or `final` fields like a DI container; type collisions or mismatched names can lead to unexpected results. |

The details of constructor selection and injection capability depend on the Mockito version and class structure. Do not rely on a speculative algorithm to mask confusing design; using **explicit constructor injection** for required dependencies is the surest way to keep objects in a valid state.

### 5.1. Pitfall: "If There Is No Mock, Mockito Will Create One"

Suppose the service adds `AuditPublisher`:

```java
final class OrderWorkflow {
    private final PaymentGateway gateway;
    private final AuditPublisher auditPublisher;

    OrderWorkflow(PaymentGateway gateway, AuditPublisher auditPublisher) {
        this.gateway = gateway;
        this.auditPublisher = auditPublisher;
    }
}

interface AuditPublisher {
    void published(String eventId);
}
```

If the test only declares `@Mock PaymentGateway gateway` and `@InjectMocks OrderWorkflow sut`, **you cannot assume `auditPublisher` is automatically created and injected**. With constructor injection, an unmatched reference parameter may receive `null`. If the SUT later calls `auditPublisher.published(...)`, the test may encounter a `NullPointerException`.

A better approach is to explicitly declare `@Mock AuditPublisher auditPublisher` when the test needs that dependency, or construct the SUT manually and pass all collaborators to the constructor:

```java
OrderWorkflow sut = new OrderWorkflow(gateway, auditPublisher);
```

Adding `Objects.requireNonNull(auditPublisher, "auditPublisher")` in the constructor helps catch wiring errors early, instead of letting them appear randomly in another business branch.

### 5.2. Multiple Mocks of the Same Data Type

Suppose:

```java
interface MessageSender {
    void send(String message);
}

final class Notifications {
    MessageSender billingSender;
    MessageSender marketingSender;
}
```

If a test has two `@Mock MessageSender` fields, field/setter injection may need **field names** to tell them apart. Use names matching the roles (`billingSender` and `marketingSender`) and avoid expecting Mockito to infer business intent from identical types. When wiring is unclear or there are multiple collaborators of the same type, **calling the constructor directly** (if the design has an appropriate constructor) is usually easier to read and more reliable.

Example illustrating naming:

```java
@Mock MessageSender billingSender;
@Mock MessageSender marketingSender;

@InjectMocks Notifications notifications;
```

Do not use assumptions about names as a substitute for behavior checks. If the goal is to verify that billing notifications use the right sender, the test should check the interaction with `billingSender` and verify nothing is sent through `marketingSender` per the specific requirement.

## 6. Common Misuses

### 6.1. Trying to Stub the SUT Annotated with @InjectMocks

```java
// Wrong idea: sut is a real object, not a Mockito mock.
when(sut.checkout(order)).thenReturn(new Receipt("O-1", "FAKE"));
```

Here Mockito **does not turn** `sut.checkout(order)` into a fake call. That call is executed by Java before Mockito finishes stubbing, so it can invoke dependencies, cause side effects, or throw exceptions. Afterward, Mockito may also report `MissingMethodInvocationException` because `when(...)` did not receive a valid mock invocation.

Replace with:

```java
when(gateway.charge(order)).thenReturn("TX-101");
Receipt actual = sut.checkout(order);
assertEquals(new Receipt(order.id(), "TX-101"), actual);
```

This way, the test checks the real algorithm and only controls the payment gateway.

### 6.2. Verifying the SUT Itself Like a Mock

```java
// Wrong: if sut only has @InjectMocks, it is not a mock.
verify(sut).checkout(order);
```

Mockito may report `NotAMockException`. Verify the outcome using `assertEquals(...)`; if you need to check that the SUT requested persistence, use `verify(repository).save(...)`. What matters is not "how many times a method on the SUT was called," but the behavior the SUT produces.

If you **intentionally** create a spy for the SUT using `@Spy` with proper setup, then it can be a target for `verify`. However, spying on the SUT just to count internal calls often makes tests brittle, especially during refactoring.

### 6.3. Expecting @InjectMocks to Generate Mocks for Every Field

```java
@InjectMocks CheckoutService sut;
// Missing @Mock PaymentGateway and @Mock ReceiptRepository.
```

Mockito is not responsible for automatically instantiating a complete mock graph. Depending on the constructor and class structure, instantiation may fail, or the SUT may lack a dependency and fail when used. Explicitly declare the needed mocks and treat wiring errors as a signal to fix the fixture.

### 6.4. Thinking @InjectMocks Is Spring's @Autowired

`@InjectMocks` does not look up beans from an application context, does not handle `@Qualifier` per a Spring container, and does not automatically load environment configuration files. In pure Mockito unit tests, **you control creating test doubles**.

Conversely, in Spring tests using `@Autowired`/test contexts, injection mechanisms may be governed by Spring and mock annotations tailored to Spring depending on the version/framework. Do not mix the two setup styles and assume they are always equivalent.

### 6.5. Confusing Mock and Spy When Real Code Must Run

If you use:

```java
@Mock CheckoutService sut;
```

then `sut` is a **mock of CheckoutService**, which normally **does not run the real logic** of `checkout`. This is rarely the right way to unit test `CheckoutService` itself.

If you use:

```java
@InjectMocks CheckoutService sut;
```

then `sut` is a real object receiving mock dependencies.

If you use a spy on a real object, Mockito can execute real code when unstubbed; in particular, `when(spy.method())` may run the real method **right during configuration**. Use `doReturn(value).when(spy).method()` in cases where real calls must be avoided, though reconsider if a spy is only compensating for a design lacking clear boundaries.

## 7. When to Choose @InjectMocks vs. Manual `new`?

| Situation | Usually clearer choice | Why |
| --- | --- | --- |
| Small SUT, constructor takes 1–3 dependencies, all mocks clearly declared | Either `@InjectMocks` or manual `new` works well | Annotation saves a bit of boilerplate; constructor displays wiring. |
| SUT has multiple constructors, optional dependencies, or confusing overloads | Manual `new SUT(deps...)` | Transparent initialization path; constructor changes are caught at compile time. |
| Multiple dependencies of the same interface | Manual assembly via constructor | Avoids guessing name-matching rules in setter/field injection. |
| Some dependencies are real value objects/configs, some need mocking | Manual `new` with both real values and mocks | `@InjectMocks` does not auto-supply every configuration parameter, especially unmockable types. |
| SUT is built via a builder/factory with business rules | Use the exact factory or constructor used in production | Test reflects valid object construction. |
| Want to use Mockito annotations to initialize mocks | `@Mock` with `MockitoExtension` | `@InjectMocks` is not mandatory. |
| Want to test the collaborator's own logic | Use the real collaborator as the SUT of its own test | Do not use a mock to "test" the algorithm of the object being mocked. |

There is no rule saying "using Mockito means you must use `@InjectMocks`." Many good tests only need `mock(...)` or `@Mock` and instantiate the SUT manually. Forcing Mockito to pick a constructor automatically brings no benefit if the test becomes harder to understand.

## 8. Does @InjectMocks Check Injection Completeness?

**Do not treat `@InjectMocks` as a dependency graph verification tool.** Mockito may not report an error merely because a dependency failed to inject. Failures will manifest differently depending on object creation, constructors, and how the object is used later.

Therefore, combine:

1. **Constructor injection for required dependencies**, optionally validating with `Objects.requireNonNull` to fail fast when wiring is missing.
2. **Tests that only describe observable behavior**, including return values and essential side effects.
3. **Explicit SUT assembly** when there are multiple constructor choices, overlapping dependency types, or special dependencies.
4. **Integration tests** where real application wiring is verified if using a DI container; Mockito unit tests cannot prove every production bean and configuration is correct.

For example, a test that only runs `assertNotNull(sut)` after `@InjectMocks` **is not enough** to prove every dependency was injected. An object can exist even when an essential collaborator is still `null`.

## 9. Relation to Matchers, Verify, and ArgumentCaptor

Distinguishing the real SUT from mocks affects the three Mockito technique groups commonly learned next:

### 9.1. Argument Matchers Apply at Mock Invocations

Suppose the payment gateway also accepts a currency:

```java
when(gateway.charge(eq(order), eq("VND"))).thenReturn("TX-101");
```

This is a **syntax example** when `PaymentGateway` has an overload `charge(Order, String)`; it is not in the single-parameter interface version of the main example.

If you use `any()` or `eq(...)` for one argument, other arguments in the same Mockito call must also use matchers, such as `eq(order)` instead of mixing raw `order` with `anyString()`. Prefer exact values when the test needs to guard the right currency.

### 9.2. Verify Dependencies When Interaction Is a Contract

For example, when failure must not persist:

```java
when(gateway.charge(order)).thenThrow(new IllegalStateException());
assertThrows(IllegalStateException.class, () -> sut.checkout(order));
verifyNoInteractions(repository);
```

This is a test of **real behavior** in the SUT. If the requirement is merely returning the correct total, prefer `assertEquals` over verifying every internal getter/utility call.

### 9.3. ArgumentCaptor Is Used to Inspect Objects the SUT Sends to a Mock

If `Receipt` is created by the SUT inside `checkout` and you want to inspect its two fields separately:

```java
ArgumentCaptor<Receipt> captor = ArgumentCaptor.forClass(Receipt.class);
verify(repository).save(captor.capture());

Receipt saved = captor.getValue();
assertEquals("O-1", saved.orderId());
assertEquals("TX-101", saved.transactionId());
```

Import `org.mockito.ArgumentCaptor`. This example assumes the mock repository was passed into the SUT and `checkout` ran successfully. Since `Receipt` is a record with a useful `equals`, `verify(repository).save(expected)` is usually shorter and clearer; do not use a captor if it does not make the test express the requirement better.

**Key takeaway:** `@InjectMocks` only assists with **wiring**. Stubbing, matchers, and verification are still performed on **mock collaborators**; assertions check behavior on the **real SUT**.

## 10. Troubleshooting by Symptom

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `@Mock`/`@InjectMocks` field is `null` when test runs | `MockitoExtension` or `openMocks` not activated | Use the proper annotation initialization mechanism for your JUnit runner. |
| `NotAMockException` on `verify(sut)` | `sut` is a real object marked `@InjectMocks` | Assert outputs or verify dependency mocks. |
| `MissingMethodInvocationException` from `when(sut.realMethod())` | Stubbing a real method on the SUT | Stub calls on dependency mocks, then call the real SUT. |
| `NullPointerException` inside SUT | Dependency was not injected or real null-handling logic is wrong | Inspect the constructor, `@Mock` fields, required parameters, and test data; do not assume a Mockito bug. |
| Mockito did not pick the right collaborator of the same type | Duplicate mock types/names or ambiguous constructor injection | Name clearly or assemble the SUT manually via constructor. |
| Test is green yet only asserts values configured in a mock SUT | The business object itself was mocked | Use a real SUT and mock only external dependencies. |
| `UnnecessaryStubbingException` with MockitoExtension | An unused stub exists | Remove unused stubs; move setup closer to the test that needs it. |
| `Wanted but not invoked` for repository | SUT did not call repo, or verified wrong mock/arguments | Check the contract and SUT behavior; fix test or real logic per requirements. |
| Test fails after refactoring only because internal call order changed | Too many `verify`/`InOrder` checks not belonging to requirements | Prioritize observable outputs and side effects; keep only essential interactions. |

Errors related to the Java agent, Byte Buddy, or ability to mock `final` classes are **separate environment/mock maker issues**. They do not change the meaning of `@InjectMocks`: this annotation still only designates the object receiving dependencies in the test, and never automatically turns the SUT into a Mockito mock.

## 11. Self-Check Practice Exercises

### Exercise A — Predict Behavior Before Running

Given the declarations:

```java
@Mock PaymentGateway gateway;
@Mock ReceiptRepository repository;
@InjectMocks CheckoutService sut;
```

Answer:

1. Does `sut.checkout(order)` execute the Java logic inside `CheckoutService`?
2. If you call `verify(sut).checkout(order)`, what problem can happen?
3. If `@Mock ReceiptRepository repository` is omitted, can you conclude Mockito automatically creates a repository for the SUT?
4. If a test only calls `when(gateway.charge(order)).thenReturn("TX-1")` and never calls `sut.checkout(order)`, has the test verified the SUT's behavior?

**Guided answers:** (1) Yes; (2) A normal SUT is not a mock, so `verify` is invalid; (3) No; (4) Not yet — that only sets up the dependency's response.

### Exercise B — Write Two Equivalent Setups

Write two JUnit tests for the scenario "successful checkout creates and saves a receipt":

- The first test uses `@Mock`, `@InjectMocks`, and `MockitoExtension`.
- The second test uses only `@Mock` with `MockitoExtension` and calls `new CheckoutService(gateway, repository)` manually.

Both tests must assert the same outcome and check the exact side effect. There is no need to verify call counts on every collaborator.

### Exercise C — Spot a Missing Dependency

Add `AuditPublisher` as a required dependency to `CheckoutService`, and add an audit call after saving the receipt. Write a test with `@InjectMocks` that forgets to declare the audit mock; describe what can happen. Then fix it by declaring the full dependency or constructing the SUT explicitly and passing the value into the constructor.

Be sure to add `Objects.requireNonNull(auditPublisher)` if the service cannot operate validly without a publisher.

### Exercise D — Pick the Right Tool

For each goal, choose **mock, @InjectMocks, spy, fake**, or a real object:

| Goal | Usually appropriate approach |
| --- | --- |
| Test `PriceCalculator`'s total calculation algorithm | Instantiate a real `PriceCalculator`, assert the result; Mockito may not be needed. |
| Simulate payment gateway returning code `TX-101` | Use a stub/mock for `PaymentGateway`. |
| Check the service calls `ReceiptRepository.save` with the right data | Real service created via constructor or `@InjectMocks`; verify repository mock, use captor if needed. |
| Simulate a working data store without a DB | Use an in-memory fake repository. |
| Need to preserve real collaborator behavior and replace only part of it | Consider a spy with awareness of real calls and side effects. |

### Checklist Before Using @InjectMocks

- [ ] The SUT is a real class with behavior to test, not a collaborator to stub.
- [ ] Every important dependency is declared `@Mock`/`@Spy` or supplied explicitly.
- [ ] JUnit Jupiter has `MockitoExtension` or an equivalent mock-opening mechanism enabled.
- [ ] Intentionally chose `@InjectMocks` over `new` to keep the fixture readable.
- [ ] Did not assume `@InjectMocks` proves every dependency was injected.
- [ ] Only stubbing fake dependencies and only verifying interactions that are part of the contract.
- [ ] The test evaluates the result of **real logic**, not merely echoing values configured on a mock.

**Conclusion:** `@Mock` creates fake collaborators to control responses and check interactions. `@InjectMocks` helps wire those collaborators into the **real SUT**; it does not turn the SUT into a mock, does not replace a DI container, and does not guarantee complete wiring. When in doubt about how dependencies are injected, creating the SUT directly via its constructor usually makes the test clearer. Sustainable unit tests run real logic where it needs testing and mock only external boundaries.
