# When to Fix the Design Instead of Adding Mocking Techniques

> **Chapter:** Testable Design. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson helps learners decide when to use test doubles/Mockito to isolate dependencies, and when difficulty in unit testing is actually a signal to improve Java design. Techniques such as stubbing, argument matchers, `verify`, and `ArgumentCaptor` are only valuable when serving a clear testing requirement.

## 1. Root Question: Is the Test Hard Because of Dependency Control or Unclear Responsibility Design?

Look at two scenarios:

- **Scenario A — Using mocks is appropriate:** `CheckoutService` receives `PaymentGateway` through its constructor. The test needs to simulate the gateway returning a transaction ID or throwing an error, then verify the service handles it properly. A Mockito mock/stub fits the exact need.
- **Scenario B — Revisit the design:** `CheckoutService` instantiates an HTTP client itself, reads configuration from global variables, reads the system clock, saves to a database, and sends an email all in one long method. To write one test, the learner has to mock constructors, static methods, multi-level call chains, and multiple internal states. The amount of mocking technique is compensating for a hard-to-control responsibility boundary.

Both can be tested with modern tools, yet the difference lies in **the problem being solved**. If the boundary between business logic and external systems is already clear, use test doubles. If boundaries are hidden or one object carries too many responsibilities, **just-enough design changes** usually make both code and tests easier to maintain.

Do not use mock count as a rigid rule. A class orchestrating multiple dependencies can be legitimate. What matters is that those dependencies can be explained by the class's responsibility, are passed in from outside, and tests describe behavior rather than internal execution steps.

## 2. Signs That Design Improvement Should Come First

| Sign when writing tests | Real underlying difficulty | Direction to consider |
| --- | --- | --- |
| Having to intercept `new HttpClient(...)`, `new JdbcRepository(...)` right inside a business method | SUT decides how to initialize infrastructure dependencies itself | Separate construction from use; inject interfaces or factories at appropriate boundaries. |
| Needing to mock `Instant.now()`, `UUID.randomUUID()`, or global state in almost every test | Results depend on hidden, non-deterministic data sources | Inject `Clock`, an ID source, or a data provider when control is genuinely needed. |
| Having to use `RETURNS_DEEP_STUBS` to stub `a.getB().getC().doWork()` | SUT knows too deeply about collaborator structure | Elevate meaningful operations to explicit contracts; consider a wrapper/adapter or higher-level method. |
| Needing to spy on the SUT itself and stub some of its internal methods | One class holds multiple responsibilities or tests depend on implementation | Separate pure logic from I/O; extract collaborations into separate dependencies. |
| Tests must `verify` dozens of calls, exact order, and exact counts | Tests describe the implementation algorithm rather than requirements | Assert outputs, state, or business side effects; only verify contract-level interactions. |
| Every small branch requires configuring 6–10 unrelated mocks | The method may mix validation, calculation, service calls, and data mapping | Consider splitting responsibilities; keep orchestration concise. |
| Having to add setters/public methods just so tests can call `private` methods | Missing suitable test seams, or testing private details | Test behavior via public API; extract genuinely independent collaborators if needed. |
| Third-party library mocks leak throughout the domain | Business logic depends directly on SDK details | Place a thin adapter/gateway to translate external APIs into domain-appropriate interfaces. |

**Note:** these are signals to evaluate, not absolute proof that a design is wrong. Modern Mockito supports many mock types, including final classes and, under suitable configurations, static/constructor mocking. The ability to mock something **does not automatically prove** that technique should be used in every test.

## 3. Decision Framework: Use Mocks or Refactor?

Before adding a special mocking technique, answer in order:

1. **What behavior needs protection?** For example: "successful payment must save a receipt with the exact transaction ID"; "gateway error must not write data."
2. **Which dependency creates uncontrollability?** Identify I/O, time, randomness, environment, stateful objects, or external APIs. Do not mock value objects and pure functions just because they appear in calls.
3. **Is there already a clear seam?** A seam is a point where a collaborator can be swapped without editing the SUT's algorithm, such as a constructor parameter, factory, or domain interface.
4. **Would extra mocking techniques couple the test to internal details?** If tests must know which method the SUT calls first, which intermediate objects it creates, or how many layers it traverses, consider refactoring.
5. **Does changing the design improve production code clarity too?** A small interface at the payment gateway boundary is usually helpful. Creating interfaces for every value object, calculation, or getter solely for Mockito is usually overkill.
6. **Are refactoring cost and risk acceptable?** For legacy code or unmodifiable APIs, specialized mocking techniques can serve as a narrow, temporary bridge alongside tests protecting existing behavior.

A quick reminder flow:

```text
Can you clearly state the behavior to test?
  ├─ No → clarify requirements/contract first.
  └─ Yes
       ↓
Is the dependency already passed through an easily swappable boundary?
  ├─ Yes → use a stub, fake, or Mockito mock at that boundary.
  └─ No
       ↓
Does extracting the dependency also improve production code?
  ├─ Yes → small refactor, add a clear seam, then write tests.
  └─ No / cost too high
       → consider narrowly scoped mocking techniques;
         keep tests behavioral and note areas for improvement.
```

## 4. Example 1: Fix Boundaries Instead of Mocking Constructors and I/O

Suppose a payment method does all three jobs: creates an HTTP gateway, creates a JDBC store, and computes the result.

### 4.1. Hard-to-Isolate Initial Design

The snippet below is **illustrative code**; the infrastructure classes are not defined:

```java
public Receipt checkout(Order order) {
    PaymentGateway gateway = new HttpPaymentGateway(httpConfig);
    ReceiptStore store = new JdbcReceiptStore(dataSource);

    String transactionId = gateway.charge(order);
    Receipt receipt = new Receipt(order.id(), transactionId);
    store.save(receipt);
    return receipt;
}
```

With this structure, testing `checkout` has to deal with how `HttpPaymentGateway` and `JdbcReceiptStore` are constructed. If real adapters perform work upon instantiation or invocation, unit tests risk touching the network and database. Tests could use constructor mocking to intercept both `new` statements, yet would become aware of implementation details that the requirement "save receipt after payment" does not demand.

**Required change:** move adapter instantiation responsibility to application wiring (composition root), while the service only uses contracts received through the constructor.

### 4.2. Design After Refactoring

Here is a complete Java 17 example at the business-class level. Place the code below in `src/main/java/training/mockdesign/CheckoutService.java`; records and interfaces used only within the package should be declared package-private.

```java
package training.mockdesign;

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

interface ReceiptStore {
    void save(Receipt receipt);
}

public final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptStore store;

    public CheckoutService(PaymentGateway gateway, ReceiptStore store) {
        this.gateway = Objects.requireNonNull(gateway);
        this.store = Objects.requireNonNull(store);
    }

    public Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");
        String transactionId = gateway.charge(order);
        Receipt receipt = new Receipt(order.id(), transactionId);
        store.save(receipt);
        return receipt;
    }
}
```

In production, bootstrap code instantiates `HttpPaymentGateway` and `JdbcReceiptStore` from real configuration and passes both into `new CheckoutService(gateway, store)`. In tests, we pass stubs/mocks. The logic of `checkout` does not need to know how collaborators are created.

Notice one detail: `new Receipt(...)` **remains inside the SUT**. It is a value object created as part of the business outcome, not an infrastructure connection with side effects. There is no need to turn every `new` call into a factory.

### 4.3. JUnit + Mockito Tests After Refactoring

Saved in `src/test/java/training/mockdesign/CheckoutServiceTest.java`. The example assumes the project is configured with compatible JUnit Jupiter, Mockito, and `mockito-junit-jupiter`.

```java
package training.mockdesign;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptStore store;

    @Test
    void thanhToanThanhCongThiLuuBienNhanDungNoiDung() {
        Order order = new Order("O-17", 50_000);
        when(gateway.charge(order)).thenReturn("TX-42");
        CheckoutService sut = new CheckoutService(gateway, store);

        Receipt actual = sut.checkout(order);

        Receipt expected = new Receipt("O-17", "TX-42");
        assertEquals(expected, actual);
        verify(store).save(expected);
    }

    @Test
    void gatewayBaoLoiThiKhongLuuBienNhan() {
        Order order = new Order("O-18", 60_000);
        when(gateway.charge(order))
                .thenThrow(new IllegalStateException("gateway unavailable"));
        CheckoutService sut = new CheckoutService(gateway, store);

        assertThrows(IllegalStateException.class, () -> sut.checkout(order));
        verifyNoInteractions(store);
    }
}
```

Here **Mockito is the right choice**: dependency boundaries are clear, the test stubs gateway responses, and then uses assertions and `verify` to confirm business rules. There is no need to mock constructors, database clients, or the `Receipt` class.

The success test checks two requirements: returning the right receipt and requesting persistence of the right receipt. The failure test checks the condition that nothing is saved after gateway failure. Do not add `verify(gateway).charge(order)` or `verifyNoMoreInteractions(...)` out of habit if they do not protect a distinct requirement.

### 4.4. Is `ArgumentCaptor` Needed?

If `Receipt` can be compared using `equals`, `verify(store).save(expected)` is already clear and concise. Only use `ArgumentCaptor<Receipt>` when you must inspect an object created by the SUT that is inconvenient to compare as a whole—for example, an object holding many properties where the test only cares about a few business attributes. Do not turn captors into a mechanism for inspecting every internal structure.

Similarly, an overly broad matcher like `verify(store).save(any())` can let a wrong receipt pass the test. When data contents are a requirement, check the exact content via a concrete argument, `argThat(...)`, or a purposeful captor.

## 5. Example 2: Extract Non-Deterministic Data Sources Instead of Mocking Static Everywhere

Suppose `ReminderPlanner` computes reminder times using `Instant.now()`:

```java
Instant nextAt(java.time.Duration delay) {
    return java.time.Instant.now().plus(delay);
}
```

Tests checking the exact `nextAt` value would have to compute against wall-clock time, set tolerance windows, or intercept the static call. Such tests are prone to flakiness and struggle to verify date/time boundary conditions.

When time is a dependency of a business rule, Java already has the standard **`Clock`** abstraction. We can pass a clock into the constructor:

```java
package training.mockdesign;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class ReminderPlanner {
    private final Clock clock;

    public ReminderPlanner(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public Instant nextAt(Duration delay) {
        Objects.requireNonNull(delay);
        if (delay.isZero() || delay.isNegative()) {
            throw new IllegalArgumentException("delay must be positive");
        }
        return clock.instant().plus(delay);
    }
}
```

Testing **without Mockito**:

```java
package training.mockdesign;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReminderPlannerTest {
    @Test
    void tinhThoiDiemNhacCoDinh() {
        Instant fixed = Instant.parse("2026-01-01T09:00:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);
        ReminderPlanner planner = new ReminderPlanner(clock);

        Instant result = planner.nextAt(Duration.ofMinutes(30));

        assertEquals(Instant.parse("2026-01-01T09:30:00Z"), result);
    }
}
```

In production, the composition root can use `new ReminderPlanner(Clock.systemUTC())`. Tests use `Clock.fixed(...)` to control time, yielding repeatable results.

**Distinguishing the issue:** If time is used solely for logging and does not affect tested behavior, injecting a clock may not be necessary. If time affects expiration policies, payment deadlines, or time zones, expressing it as a dependency usually makes the design clearer.

Similar cases include randomly generated IDs (`Supplier<UUID>`), controlled random number sources, or environment-based locale selectors. Pick the smallest sufficient abstraction; do not build a complex provider framework for every value.

## 6. Example 3: Many Mock Layers Signal Overly Deep Coupling

Consider this hypothetical snippet:

```java
String currency = customerClient
        .fetchCustomer(customerId)
        .getSettings()
        .getBillingProfile()
        .getCurrency();
```

A test might have to create four mocks and stub each step, or use `RETURNS_DEEP_STUBS` to shorten stubbing. Yet the service only needs to know **the customer's billing currency**; traversing `Settings` and `BillingProfile` is a client model detail.

A refactoring direction can be a meaningful port:

```java
public interface BillingPreferences {
    String currencyFor(String customerId);
}
```

Then the SUT simply calls `billingPreferences.currencyFor(customerId)`. The external adapter handles accessing the customer API, traversing data structures, and handling formatting. Business tests stub the result of `currencyFor(...)` directly.

The benefit is not merely fewer mocks. The service is also decoupled from the SDK's nested structure, so renaming `getSettings()` or adding another DTO layer in the SDK primarily affects only the adapter.

**Do not refactor mechanically:** If the SUT is genuinely responsible for processing that hierarchical structure, verifying each layer can be appropriate. Only create a wrapper when it expresses a **useful behavior at the boundary**, not merely to hide a single line of code.

## 7. When Is Adding Mocking Techniques Still Better Than Refactoring?

Not every difficult test is a design problem. The following cases often justify using Mockito or test doubles directly:

| Situation | Practical choice | Why |
| --- | --- | --- |
| SUT already takes dependencies via constructor and only needs success/failure simulation | `when(...).thenReturn(...)`, `thenThrow(...)`, or hand-written stub | Boundary is already clear; extra abstraction adds no value. |
| Sending events, emails, or writing commands to an external port is a requirement | `verify(...)` the required calls/arguments | Interaction with the collaborator is part of observable behavior. |
| SUT builds an object and passes it to a collaborator; need to check that object's data | `ArgumentCaptor` or `argThat(...)` | Verifies business side effects without exposing objects from the SUT solely for tests. |
| A third-party adapter is hard to replace and its API is outside your control to edit | Mock a small wrapper, or mock the SDK directly if simple and stable | Broad refactoring may exceed the problem's scope. |
| High-risk legacy code with no protective tests yet | Use static/constructor mocks **in a narrow scope** to write characterization tests first | Locks down current behavior before separating responsibilities step by step. |
| A real object has mostly simple behavior with only one branch needing control | Consider an intentional spy, if real methods have no unwanted side effects | No need to replace the entire object with a mock; understand the difference between spy and mock. |

Mockito can provide static mocking within a managed scope (e.g., `mockStatic`) and constructor mocking (`mockConstruction`) in compatible environments/dependencies. These tools are helpful for legacy or unmodifiable code. However, every test using them should be read by looking at **which dependency is being intercepted**, avoiding turning them into the default way around unclear designs.

With spies, remember `when(spy.method())` may invoke the real method during setup. If using a spy and needing to avoid the real call while stubbing, consider the `doReturn(value).when(spy).method()` syntax. Do not use a spy to hide that the SUT is doing too many independent jobs.

## 8. Do Not Let Interaction Testing Become a Mirror of the Implementation

A test like the following is brittle if the requirement is simply "return the right total":

```java
verify(discountPolicy).loadRules(customerId);
verify(discountPolicy).calculate(order);
verify(taxService).compute(order);
verify(roundingService).round(any());
verifyNoMoreInteractions(discountPolicy, taxService, roundingService);
```

If a refactor merges two calculation steps or swaps the order of two independent operations while **the result stays right**, the test can fail even though public behavior did not change. Nor does the test assert that the monetary amount is right.

Conversely, some interactions are **true contracts**:

- If payment fails, the receipt **must not** be saved and no success notification may be sent.
- A money transfer command must be sent **exactly once** to the payment gateway, because calling twice could cause duplicate transactions.
- After saving, an event with specific business contents must be published, if that is a system commitment.

In these cases, `verify`, `times(1)`, or order checking can be right; clearly explain **why the count/order is a requirement**, rather than locking down every call by default. For requirements where transactions must not duplicate on retry, interaction tests should be paired with testing idempotency mechanisms at an appropriate level.

A pragmatic criterion:

> If changing how a calculation is written or how code is organized while preserving the contract breaks the test, re-examine the test. If changing call order or invocation count alters observable behavior or business safety, verifying that interaction may be essential.

## 9. Controlled Refactoring to Avoid Changing Behavior

Prefer **one seam at a time**. Do not rewrite an entire service just because current tests have many mocks.

1. **Lock down behavior first:** List inputs, outputs, exceptions, and side effects to preserve. If possible, add runnable characterization tests or integration-level tests to record old behavior.
2. **Identify the root cause of testability pain:** self-instantiated dependencies, hidden I/O, implicit time, shared state, SDK call chains, or multiple responsibilities co-located in one class?
3. **Choose small split points:** constructor injection for required dependencies; factory when per-operation object creation is genuinely needed; `Clock` for time; adapter for SDKs.
4. **Move wiring to the application boundary:** Put configuration, resources, and implementation selection in the composition root; ensure client, transaction, and connection lifecycles remain accurate.
5. **Preserve algorithms and side-effect semantics:** Do not accidentally change payment/persistence order, change exceptions, drop retries, shift transaction boundaries, or alter error-handling rules.
6. **Replace complex tests with behavioral tests:** Use stubs/mocks at the new seam, assert observable values; verify meaningful actions. Do not keep tests checking internal call paths if they carry no business value.
7. **Verify at multiple layers:** Unit tests protect logic; integration/contract tests protect real adapters and wiring. Unit tests with mocks are not enough to prove HTTP clients, configuration, or database adapters work properly.

### Scope Selection Flowchart

```mermaid
flowchart TD
    A[Unit test is hard to write or brittle] --> B{Clear dependency boundaries exist?}
    B -->|Yes| C[Use stub/mock to control collaborators]
    B -->|No| D{Extracting a seam makes production code clearer?}
    D -->|Yes| E[Small refactor: inject dependency or adapter]
    D -->|Not yet possible| F[Narrowly scoped special mock to protect legacy]
    E --> G[Behavioral tests and verify real wiring]
    C --> G
    F --> H[Record design debt; move toward seams when appropriate]
```

## 10. Ways "Redesigning for Testability" Easily Goes Too Far

Not every change that increases mockability improves the design:

| Overreaction | Risk | Better approach |
| --- | --- | --- |
| Creating interfaces for every class, including value objects | Increases file count, abstractions, and reduces code readability | Only abstract dependencies with multiple useful implementations or needing clear boundaries. |
| Making every private method public | Expands API unnecessarily, creates new commitments | Test behavior via public API; extract a separate class if there is an independent responsibility. |
| Adding `if (isTestMode)` to skip network/database | Production code contains special branches, hard to trust | Inject adapters so tests swap implementations. |
| Removing all `new` from business code | Makes creating ordinary lists/value objects convoluted | Only extract construction with side effects, lifecycles, or variations needing control. |
| Mocking pure calculations too | Tests duplicate mock logic instead of testing the calculation | Use real objects and assert outcomes. |
| Splitting one service into many tiny classes just to reduce mock counts | Fragmented architecture, hard to trace business flows | Split by clear responsibilities; measure benefit by understandability and ease of change. |
| Mocking all dependencies and skipping integration tests | Miswiring, misconfiguration, or contract mismatches with real systems go undetected | Combine unit tests with integration/contract tests at external boundaries. |

**Deciding question:** After refactoring, would a developer reading only the production code understand the separation of responsibilities better? If a change only makes Mockito "easier to stub" while making the design less natural, reconsider it.

## 11. Practice Exercises and Self-Check Questions

### Exercise A — Diagnose Before Mocking

An `InvoiceService.generate(invoiceId)` directly calls `LocalDate.now()`, reads `System.getenv("TAX_REGION")`, instantiates `HttpTaxClient`, calculates tax, and calls `SmtpMailClient.send(...)`. You need to test "tax is computed accurately for the selected region" and "if tax fails, no email is sent."

Identify **at least three valuable seams**. Hint: turn date/tax region into inputs or meaningful providers; wrap the tax gateway in an interface; pass the mail sender via constructor. Describe whether pure tax tests need an SMTP mock, or whether tax calculation can be extracted into pure logic.

**Passing criteria:** each proposed abstraction has a clear responsibility in production; tests can exercise success/failure scenarios without using the network.

### Exercise B — Choose Between `verify` and Assertions

For the following three requirements, choose the primary verification method and explain:

1. `PriceCalculator.total(items)` returns `12_500` cents.
2. `TransferService.transfer(...)` calls `bankGateway.transfer(...)` only once when the user clicks confirm.
3. `NotificationService` builds a notification with the right `recipientId` and `templateId` and forwards it to the publisher.

Hint: (1) assert the value, likely no mock needed; (2) verifying the interaction is a requirement; (3) verify concrete arguments, `argThat(...)`, or `ArgumentCaptor` if inspecting an internally constructed object is needed.

### Exercise C — Decide Whether to Refactor

You are maintaining a legacy class that uses a static SDK method and cannot be altered immediately due to an upcoming release. Describe a **two-step** strategy: (i) write characterization tests with an appropriate mocking mechanism in a narrow scope to protect behavior; (ii) in a subsequent refactor, extract an adapter, inject the collaborator, and replace the tests with behavioral verification. Point out which adapter/integration tests still need to be kept.

### Checklist Before Adding a Mockito Workaround

- [ ] I can state the behavior to protect in one business sentence.
- [ ] I have correctly identified the SUT and the collaborators to isolate.
- [ ] A test failure points to **wrong behavior**, not merely a change in internal calls.
- [ ] I considered hand-written stubs/fakes or dependency injection before using deep stubs, spies, or static/constructor mocks.
- [ ] A new seam will make production code clearer in responsibilities and easier to swap adapters.
- [ ] If forced to use a special mock, its scope is narrow, justified, and not turned into the default.
- [ ] I am not using mocked unit tests to replace all real wiring/integration checks.

**Remember:** You do not need to choose between the extremes of "everything must be mocked" or "all hard-to-test code must be rewritten." **Fix the design** when difficulty reflects hidden dependencies, mixed responsibilities, or tests deeply coupled to implementations. **Use Mockito** when collaboration boundaries are already clear and you need to control responses or verify contract-aligned interactions. The ultimate goal is tests capable of catching business bugs while surviving valid refactorings.
