# Separating Dependencies to Control Time, Randomness, and External Services

**Chapter:** Testability  
**Module Scope:** `VALIDATION_TESTING_STRATEGY`

A software component is hard to test when its results depend directly on the system clock, random values, the network, or external services. The same input can yield different outcomes across runs because real wall-clock time differs, random data changes, services respond slowly, or environments are unavailable. When these dependencies are tightly embedded inside business logic, testers struggle to reproduce failures and identify root causes.

Dependency separation is designing logic under test to receive external capabilities through substitutable interfaces or parameters. In real environments, the program uses the real clock, random generator, and adapters connected to real services. In testing, a fixed clock, deterministically seeded generator, or controlled fake/stub can be supplied. As a result, tests focus on the rules to verify and conditions can be reproduced reliably.

This lesson explains how to identify dependencies that hinder testability, separate time, randomness, and external services from business logic, choose suitable substitutes, and test integration boundaries. The focus is making behavior controllable and observable while maintaining testing against real systems wherever integration evidence is required.

After this lesson, learners can:

- Identify dependencies on clocks, randomness sources, networks, and external services.
- Explain why direct dependencies make tests hard to reproduce and diagnose.
- Design constructor injection, interfaces, or adapters to separate dependencies.
- Test time-dependent logic using a fixed `Clock` and injected timestamps.
- Test random behavior using seeds or controllable value sources.
- Use fakes, stubs, and mocks purposefully when testing external services.
- Combine unit tests, contract tests, and integration tests to verify both logic and real boundaries.
- Avoid dependency-separation approaches that degrade realism, security, or maintainability.

## 1. External Dependencies That Affect Testability

A dependency is a component or data source that the logic under consideration needs to complete its work. Dependencies may reside in the same process, the same system, or outside the application's control.

Dependencies that commonly create testing challenges include:

- **System time:** current date, current timestamp, time zone, expiration time, or schedules.
- **Randomness sources:** random numbers, UUIDs, tokens, random selections, or auto-generated data.
- **External services:** payment gateways, identity providers, email, SMS, shipping, exchange rates, or partner APIs.
- **Environment resources:** filesystems, environment variables, network settings, queues, databases, or cloud services.
- **Asynchronous actors:** schedulers, webhooks, message brokers, and background processes.

Not every dependency needs to be replaced in every test. The questions to answer are: which logic is the test verifying, which dependencies introduce variation unrelated to the goal, and which boundaries must be tested for real?

### 1.1. Signs of Hard-to-Test Design

Common indicators include:

- Business functions call `LocalDate.now()` or `Instant.now()` in multiple places.
- Logic generates random codes directly via `new Random()` or UUID inside methods.
- Business rules open HTTP connections and parse responses themselves.
- Tests must wait for a real point in time or rely on an active external service.
- Testing an error branch requires taking a real service offline.
- Tests pass only on one person's machine due to local configuration or state.
- The exact input data that triggered a failure cannot be recreated.

These signs do not automatically prove the code is poorly designed. They indicate a need to examine dependency boundaries and test objectives.

### 1.2. Separating Dependencies Does Not Mean Simulating Everything

A unit test for a fee-calculation rule can replace an exchange-rate service with a fixed value. Yet a contract test still needs to verify that the adapter sends the right request and parses the right response per contract. An integration test may call a real sandbox to check authentication, timeouts, or data formats.

If every dependency is mocked, tests may run fast without proving components can actually communicate. If every test calls real services, outcomes depend on networks and provider state, making bugs hard to reproduce. Choose the level of substitution based on the testing question.

## 2. Design Principles for Controlling Dependencies

### 2.1. Supply Dependencies from Outside

Dependency injection is passing dependencies to an object rather than letting the object construct or look them up internally. They can be passed via constructors, methods, or configuration mechanisms. Constructor injection is usually clearest because required collaborators are visible upon instantiation.

For example, an order-processing class receives `Clock` and `PaymentGateway` externally. In real execution, application configuration provides real implementations; in tests, the test provides controllable implementations.

### 2.2. Depend on Small, Meaningful Contracts

Interfaces should describe the capability the logic needs, such as `PaymentGateway.charge()` or `ExchangeRateProvider.rateFor()`. Avoid creating a massive interface wrapping a provider's entire SDK if the logic only needs a single operation.

Small contracts help:

- Swap implementations without modifying business rules.
- Build simple, understandable fakes.
- Clearly define inputs, outcomes, and possible errors.
- Test compatibility at boundaries.
- Reduce coupling of business logic to library or protocol details.

### 2.3. Separate Decision Logic from I/O Operations

Decision logic should take data and return results as purely as possible. I/O operations such as reading the clock, making HTTP calls, writing to databases, or publishing messages should sit at appropriate boundaries.

For example, a rule determining whether a promo code is active only needs the evaluation date and validity window. An orchestrating component can fetch the date from the clock and pass it to the rule. Unit tests then do not need to alter the system date.

### 2.4. Keep a Single Source of Truth per Dependency

If a flow reads the clock across multiple classes, fixing time in one place in a test might not suffice. If each class creates its own `Random`, seeding one does not control overall behavior. Determine where dependencies are created and pass them to the components that need them.

### 2.5. Clarify Lifecycle and Sharing Scope

Stateful dependencies must be lifecycle-managed. A fake recording call history can serve one test, yet should not be shared across parallel tests if its state mutates. A fixed clock is usually safe to share if immutable; a stateful random generator requires clear test ownership.

## 3. Separating Time Dependencies

Wall-clock time is a common source of variation. A test can pass today and fail tomorrow because data expired, midnight passed, or a calendar boundary changed.

### 3.1. Pass Timestamps into Business Logic

Hard-to-test example:

```java
public boolean isPromotionActive(Promotion promotion) {
    LocalDate today = LocalDate.now();
    return !today.isBefore(promotion.startDate())
        && !today.isAfter(promotion.endDate());
}
```

The method fetches the current date itself. Tests verifying the start date, end date, or out-of-range dates must rely on the actual execution date or tamper with the global clock.

A simple alternative is passing the evaluation date:

```java
public boolean isPromotionActive(
        Promotion promotion,
        LocalDate evaluationDate) {
    return !evaluationDate.isBefore(promotion.startDate())
        && !evaluationDate.isAfter(promotion.endDate());
}
```

Now unit tests can supply explicit dates and verify boundaries:

```java
@Test
void promotionIsActiveOnBothBoundaryDates() {
    Promotion promotion = new Promotion(
        LocalDate.of(2026, 5, 1),
        LocalDate.of(2026, 5, 31)
    );

    assertTrue(isPromotionActive(promotion, LocalDate.of(2026, 5, 1)));
    assertTrue(isPromotionActive(promotion, LocalDate.of(2026, 5, 31)));
    assertFalse(isPromotionActive(promotion, LocalDate.of(2026, 4, 30)));
    assertFalse(isPromotionActive(promotion, LocalDate.of(2026, 6, 1)));
}
```

The example assumes both boundary dates are inclusive. If the business uses a half-open interval or another rule, tests must reflect the agreed policy.

### 3.2. Using `java.time.Clock`

In Java applications, `Clock` is a built-in abstraction for providing the current time. You can pass a `Clock` into a constructor and call `LocalDate.now(clock)` or `Instant.now(clock)`.

```java
import java.time.Clock;
import java.time.LocalDate;

public final class PromotionService {
    private final Clock clock;

    public PromotionService(Clock clock) {
        this.clock = clock;
    }

    public boolean isActive(Promotion promotion) {
        LocalDate today = LocalDate.now(clock);
        return !today.isBefore(promotion.startDate())
            && !today.isAfter(promotion.endDate());
    }
}
```

In production configuration, `Clock.systemUTC()` or a clock in the business time zone can be used. In tests, use `Clock.fixed()`:

```java
@Test
void usesTheConfiguredEvaluationDate() {
    Clock fixedClock = Clock.fixed(
        Instant.parse("2026-05-15T10:00:00Z"),
        ZoneOffset.UTC
    );
    PromotionService service = new PromotionService(fixedClock);

    assertTrue(service.isActive(promotionForMay2026));
}
```

A fixed clock causes all calls in the test to return the same instant. An offset clock can be created with `Clock.offset()` to test time advancing by a fixed duration without waiting in real time.

### 3.3. Distinguishing Business Dates, Instants, and Time Zones

Do not use one temporal type for every purpose:

- `LocalDate` suits calendar dates not directly tied to a global instant, such as birth dates or local-calendar effective dates.
- `Instant` represents a point on the UTC timeline.
- `ZonedDateTime` combines an instant with a time zone and calendar rules.
- `LocalDateTime` contains no time zone or offset; convert to global instants with care.

If a rule depends on a local date, define the business time zone. Do not call `LocalDate.now()` using the server's default time zone if customers or contracts use another time zone.

For instance, a transaction expiring at midnight in Vietnam must be interpreted in `Asia/Ho_Chi_Minh` rather than depending on a CI runner located in another region. Tests should fix both the instant and the zone to check boundaries accurately.

### 3.4. Using Simulated Clocks for Workflows and Schedules

For logic testing "after 15 minutes", "due at 00:00", or "timed out", do not make tests sleep for minutes. Pass a clock or time abstraction into the logic, then control points in time in the test.

A simple example:

```java
Clock start = Clock.fixed(
    Instant.parse("2026-05-15T10:00:00Z"), ZoneOffset.UTC);
Clock later = Clock.offset(start, Duration.ofMinutes(16));

assertFalse(isWithinGracePeriod(start, Duration.ofMinutes(15)));
assertTrue(isWithinGracePeriod(later, Duration.ofMinutes(15)));
```

In practice, functions should accept the clock and explicit start timestamp. The snippet illustrates creating two test timestamps; it does not replace concrete application design.

### 3.5. Using Monotonic Clocks to Measure Durations

Calendar clocks can be adjusted by time synchronization, time zone changes, or administrative actions. When measuring execution duration, timeouts, or elapsed time, use a monotonic time source such as `System.nanoTime()` rather than subtracting two calendar timestamps.

A duration source can be extracted into a separate abstraction if timeout logic needs testing. Do not use `Clock.fixed()` to simulate elapsed time for every scenario, because wall-clock time and monotonic clocks serve different purposes.

## 4. Separating Sources of Randomness

Randomness introduces intentional variation. If tests do not control the randomness source, bugs can be hard to reproduce because each run generates different data.

### 4.1. Passing a Generator or Value Source

For example, logic picking a random element can accept `RandomGenerator`:

```java
import java.util.random.RandomGenerator;

public final class PrizePicker {
    private final RandomGenerator random;

    public PrizePicker(RandomGenerator random) {
        this.random = random;
    }

    public int chooseIndex(int itemCount) {
        if (itemCount <= 0) {
            throw new IllegalArgumentException("itemCount must be positive");
        }
        return random.nextInt(itemCount);
    }
}
```

In tests, a generator with a fixed seed can be passed:

```java
@Test
void selectedIndexIsRepeatableForTheSameSeed() {
    var first = new PrizePicker(new Random(42));
    var second = new PrizePicker(new Random(42));

    assertEquals(first.chooseIndex(10), second.chooseIndex(10));
}
```

Two independent generators with the same seed and identical call sequence produce the same sequence of values per the generator's algorithm. This aids test repeatability. If a test needs to verify an exact value, a fake generator returning a specified value can be used to avoid depending on algorithm internals.

### 4.2. Using a Fake Randomness Source When Exact Control Is Needed

Sometimes the goal is testing branches: picking the first item, the last item, or a boundary value. A fake can return predetermined results:

```java
final class FixedRandom implements RandomGenerator {
    private final int nextIntValue;

    FixedRandom(int nextIntValue) {
        this.nextIntValue = nextIntValue;
    }

    @Override
    public int nextInt(int bound) {
        if (nextIntValue < 0 || nextIntValue >= bound) {
            throw new IllegalArgumentException("value outside bound");
        }
        return nextIntValue;
    }

    // Other methods must be implemented, or a narrower interface used
    // matching the application's actual needs.
}
```

In real code, you can define a small interface like `IndexSource` if only one operation is needed, so fakes do not have to implement all of `RandomGenerator`. What matters is that tests can force logic through the cases to verify.

### 4.3. Fixed Seeds and Multi-Seed Testing

A fixed seed suits reproducing a specific test case. However, relying on only one seed can miss bugs dependent on a different sequence of values.

A solid strategy:

- Use fixed seeds for regression tests requiring reproducibility.
- Run a curated set of seeds to broaden data coverage in a separate test group.
- When an arbitrary seed exposes a failure, log the seed in the report for reproduction.
- Keep a regression test with the failing seed after fixing the bug.
- Avoid unrecorded random seeds in critical pipelines.

If property-based testing generates thousands of inputs, frameworks usually support recording seeds and shrinking failing cases. Store this information alongside run results.

### 4.4. Do Not Weaken Security When Controlling Randomness

Randomness used for security—such as generating authentication tokens, nonces, or keys—requires appropriate cryptographic properties. Never replace `SecureRandom` with a fixed-seed generator in production configurations just to make tests repeatable.

You can extract an interface providing token generation so unit tests check the workflow using a fake. Then separately test the adapter using `SecureRandom` and related security requirements. Tests must not expose real tokens or keys in logs.

### 4.5. Distinguishing Business Randomness from Unique Identifiers

UUIDs or auto-generated identifiers are also a form of dependency. If logic simply needs an ID, `Supplier<UUID>` or an `IdGenerator` interface can be passed. Tests use fixed IDs to keep assertions readable and reproducible.

However, if the goal is checking uniqueness or collisions, test separately using the real generator and appropriate storage. A fake returning the same ID does not prove the real ID generator avoids collisions.

## 5. Separating External Services from Business Logic

Making direct HTTP calls inside business logic couples tests to networks, endpoints, authentication, and response formats. A minor provider change can break unit tests even when business rules remain unchanged.

### 5.1. Creating Business-Meaningful Ports

For example, instead of letting `OrderService` use a payment gateway SDK directly, define a small interface:

```java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

Business logic depends on the `PaymentGateway` contract, while the concrete implementation handles provider communication:

```java
public final class OrderService {
    private final PaymentGateway paymentGateway;
    private final Clock clock;

    public OrderService(PaymentGateway paymentGateway, Clock clock) {
        this.paymentGateway = paymentGateway;
        this.clock = clock;
    }

    public OrderResult placeOrder(Order order) {
        PaymentRequest request = PaymentRequest.from(order);
        PaymentResult payment = paymentGateway.charge(request);

        if (!payment.approved()) {
            return OrderResult.paymentRejected(payment.reason());
        }

        return OrderResult.confirmed(order.id(), Instant.now(clock));
    }
}
```

The example focuses on illustrating dependency separation. In real systems, transactions, idempotency, intermediate states, and timeout handling must be defined per business rules. Never assume a synchronous payment call always returns a final outcome.

### 5.2. Provider Adapters

Adapters translate internal business contracts into concrete protocols such as HTTP/JSON, SOAP, or SDKs. They handle:

- Building requests and mapping data fields.
- Configuring endpoints, timeouts, authentication, and headers.
- Sending requests and parsing responses.
- Translating provider error codes into meaningful internal errors.
- Applying retries or circuit breakers if policy permits.
- Logging and tracing per security rules.

Business logic does not need to know HTTP status codes, header names, or SDK structures. This lets unit tests focus on business decisions while adapters are tested separately.

### 5.3. Choosing the Right Test Double

A test double replaces a real dependency in a test. Common types:

| Type | Role | When Appropriate |
|---|---|---|
| Dummy | Passed in but unused in the test | Satisfying required parameters unrelated to target behavior |
| Stub | Returns preset data or errors | Controlling success, decline, or error branches |
| Fake | Lightweight working implementation, e.g. in-memory repository | Testing stateful logic without real infrastructure |
| Mock | Records or verifies expected interactions | When interaction is part of a contract to verify |
| Spy | Wraps or observes a real object | When observing calls while keeping partial real behavior |

Do not use mocks for every dependency. If a test merely verifies a long chain of internal calls, it can become brittle under refactoring even when business behavior stays valid. Prioritize checking meaningful results; use interaction verification when calling or not calling a service is genuinely a requirement.

### 5.4. Payment Service Stub Example

```java
final class StubPaymentGateway implements PaymentGateway {
    private final PaymentResult result;

    StubPaymentGateway(PaymentResult result) {
        this.result = result;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        return result;
    }
}

@Test
void rejectedPaymentDoesNotConfirmTheOrder() {
    PaymentGateway gateway = new StubPaymentGateway(
        PaymentResult.rejected("INSUFFICIENT_FUNDS")
    );
    OrderService service = new OrderService(gateway, fixedClock);

    OrderResult result = service.placeOrder(validOrder);

    assertFalse(result.confirmed());
    assertEquals("INSUFFICIENT_FUNDS", result.reason());
}
```

The stub enables testing the decline branch without calling a real payment gateway. Another test can supply an approved result to verify the success branch.

### 5.5. Testing Errors, Timeouts, and Invalid Responses

External services do not merely return success or decline. They can time out, drop connections, return missing fields, fail authentication, or respond out of contract.

Test doubles should allow producing these cases in a controlled way. Verify:

- Does the system distinguish business declines from technical errors?
- Do timeouts lead to an undetermined state requiring reconciliation?
- Do retries follow policy and remain safe against side effects?
- Are provider errors mapped into suitable information for users and logs?
- Is invalid data rejected safely?

For payment operations, a timeout does not mean the transaction definitely failed. The provider may have processed the transaction while the response never reached the application. Use identifiers, idempotency, and appropriate status-query/reconciliation workflows rather than blindly submitting a new charge.

## 6. Testing Integration Boundaries

After separating dependencies, establish a strategy to verify real implementations and communication contracts.

### 6.1. Unit Tests for Business Logic

Unit tests use fixed clocks, controllable randomness sources, and stubs/fakes for external services. They check rules and branches quickly and reliably.

Example questions:

- Is the promo code active right on the start date and end date?
- When the selector returns the last index, does the logic handle it properly?
- When the payment gateway declines, does the order remain in the appropriate state?
- When the exchange-rate service has no data, does the business reject or apply the right fallback policy?

### 6.2. Contract Tests for Adapters

Contract tests verify both sides agree on requests, responses, schemas, error codes, and communication rules. Provider verification or an independent contract test suite can be used depending on architecture.

Items to verify:

- Paths, methods, headers, and required fields.
- Data types, timestamp formats, and currency rules.
- Status codes and error structures.
- Behavior when optional fields are absent or null.
- API versioning and compatibility.
- Handling of timeouts, retries, and idempotency if specified by the contract.

Contract tests help catch contract drift, though they do not replace all operational checks against the real service.

### 6.3. Integration Tests with Adapters or Sandboxes

Integration tests verify the adapter connects properly with the dependent system in a controlled environment. Provider sandboxes, protocol mock servers, or integration environments can be used.

Verify:

- Endpoint configuration and authentication.
- Actual requests are sent and responses parsed accurately.
- Timeouts and connection errors are handled per policy.
- Serialization/deserialization compatibility.
- Logs, traces, and correlation IDs support investigation.
- Resources and data are cleaned up after tests.

### 6.4. System/E2E Tests for Representative Journeys

Some flows require verifying multiple components working together. Maintain a representative E2E suite for critical journeys, such as creating an order, paying via sandbox, and receiving final status. There is no need to repeat every error combination at E2E if it is already thoroughly tested at lower levels.

### 6.5. Test Level Selection Matrix

| Question to Answer | Appropriate Level | Dependencies to Use |
|---|---|---|
| Is the expiration date rule accurate? | Unit | Fixed clock |
| Are all prize-selection branches handled? | Unit | Fixed-seed generator or fake |
| When the payment gateway declines, how does the order behave? | Unit | Stub PaymentGateway |
| Does the adapter send requests conforming to the contract? | Contract | Contract fixture or provider verification |
| Does the HTTP client handle responses and timeouts properly? | Integration | Protocol mock server or sandbox |
| Does the checkout flow complete across integrated components? | System/E2E | Integration environment and representative sandbox |

## 7. Designing Configuration for Safe Dependency Substitution

Separating dependencies requires clear configuration points so the real application and tests use their respective implementations.

### 7.1. Configure at the Composition Root

The composition root is where the application instantiates and wires primary objects. This is the right place to select real implementations such as `Clock.systemUTC()`, `SecureRandom`, or HTTP adapters. Tests instantiate objects directly with fakes or stubs.

Avoid letting business classes inspect environment variables or profiles to decide whether to create mocks or real implementations. That makes logic harder to follow and risks leaking test configuration into production.

### 7.2. Do Not Use Global Service Locators for Tests

A global registry or singleton lets any class pull a clock, generator, or service from a shared place. While convenient initially, this hides dependencies and compromises parallel test safety: one test swapping a fake can affect another test.

Prefer explicit dependency passing. If using a DI container, configure bindings at the composition root and maintain appropriate lifecycles.

### 7.3. Managing Configuration and Secrets

Endpoints, tokens, certificates, and keys must be configured securely. Tests use credentials dedicated to the test environment or fakes. Never embed secrets in source code, public fixtures, logs, or reports.

Ensure tests cannot accidentally call production endpoints while running in CI. Use endpoint allowlists, test profile configurations, and pre-checks before executing operations with side effects.

### 7.4. Keep Real Implementations Observable

Real adapters need sufficient logging and tracing to distinguish connection errors, authentication errors, protocol errors, and business errors. Use correlation IDs across services whenever possible. Do not log full sensitive payloads unnecessarily.

## 8. Design Mistakes When Separating Dependencies

### 8.1. Creating Interfaces for Every Class

Not every class needs an interface merely so it can be mocked. Interfaces should represent meaningful boundaries, especially when multiple implementations exist or I/O must be separated from logic. Unnecessary abstractions increase component count and maintenance cost.

### 8.2. Mocking Too Deeply into Internal Details

If a test must mock multiple internal methods in a long chain, it may depend on implementation rather than behavior. Consider extracting pure logic, using fakes at boundaries, or asserting business outcomes.

### 8.3. Using Fakes Incompatible with Real Implementations

Fakes can oversimplify behavior and unintentionally omit critical rules like transactions, unique constraints, timeouts, or event ordering. Contract tests or integration tests are required to expose discrepancies between fakes and real implementations.

### 8.4. Creating a Mutable Global Clock

A global clock can cause parallel tests to interfere with one another. Prefer passing clocks per object or test scope. If a global mechanism is unavoidable, reset it safely and do not run tests that mutate it concurrently.

### 8.5. Using Fixed Seeds in Real Environments

Fixed seeds suit reproducible testing, yet they destroy the unpredictability required for security tokens or production random data. Business randomness must be separated from cryptographic randomness.

### 8.6. Simulating Time While Ignoring Time Zones

A fixed UTC clock does not by itself prove local-date logic works correctly. Define the business time zone and test timestamps near day boundaries and daylight saving transitions if applicable to the operating domain.

### 8.7. Testing Only Fakes Without Testing Real Adapters

Passing unit tests with stubs only prove the logic handles simulated responses. Contract/integration tests are necessary to confirm adapters and configurations actually communicate properly.

## 9. Comprehensive Example: Testing a Delivery Fee Service

Suppose delivery fees depend on order timestamp, randomly picking a partner when multiple partners quote the same price, and an external routing service returning distance.

### 9.1. Hard-to-Test Initial Design

A single class might call `Instant.now()`, `new Random()`, and an HTTP client inside the same method. Tests must wait for real time, cannot control the chosen partner, and need a live routing service. When a test fails, it is hard to know whether the fault lies in fee rules or the external service.

### 9.2. Separating Dependencies

Define small contracts:

```java
public interface RouteDistanceProvider {
    Distance distanceFor(Address origin, Address destination);
}

public interface PartnerSelector {
    Partner select(List<Partner> candidates);
}
```

The fee service receives dependencies:

```java
public final class DeliveryFeeService {
    private final Clock clock;
    private final RouteDistanceProvider routeProvider;
    private final PartnerSelector partnerSelector;

    public DeliveryFeeService(
            Clock clock,
            RouteDistanceProvider routeProvider,
            PartnerSelector partnerSelector) {
        this.clock = clock;
        this.routeProvider = routeProvider;
        this.partnerSelector = partnerSelector;
    }

    public DeliveryQuote quote(
            Address origin,
            Address destination,
            List<Partner> candidates) {
        Instant quotedAt = Instant.now(clock);
        Distance distance = routeProvider.distanceFor(origin, destination);
        Partner partner = partnerSelector.select(candidates);
        Money fee = calculateFee(distance, partner, quotedAt);
        return new DeliveryQuote(fee, partner.id(), quotedAt);
    }
}
```

The `calculateFee` function should be extracted into a pure rule if possible. The example focuses purely on dependency boundaries; real partner selection must handle empty lists, unavailable partners, and priority policies.

### 9.3. Testing Logic with Fakes

- Fix the clock to test time-based pricing tiers.
- Use a fake route provider returning known distances.
- Use a stub selector returning a deterministic partner.
- Verify fee, partner, and timestamp in the result.
- Test boundary distances and cases with no eligible partner.

### 9.4. Testing Adapters Separately

An integration test uses a protocol mock server or sandbox environment to verify the adapter sends accurate addresses, handles units of measurement, parses responses, and handles timeouts and errors. Contract tests verify request/response schemas. A representative E2E test verifies the delivery booking flow in an integration environment.

### 9.5. Evidence and Limitations

Unit tests prove fee-calculation rules under deterministic inputs. Contract tests prove communication structure complies with the contract. Integration tests prove the adapter handles protocol in the chosen environment. E2E proves components coordinate within a journey. Reports must state which dependencies used fakes, sandboxes, or real services to avoid overstating tested scope.

## 10. Project Adoption Process

Apply these steps when a component is hard to test due to external dependencies:

1. **Identify target behavior:** describe rules, inputs, results, and risks.
2. **List dependencies:** time, randomness sources, services, data, resources, and environment.
3. **Locate dependency creation points:** find where clocks are called, generators initialized, or clients built.
4. **Choose appropriate boundaries:** pass parameters, use small interfaces, or introduce adapters.
5. **Configure real implementations:** wire clocks, generators, and adapters at the composition root.
6. **Build targeted test doubles:** fixed clocks, seeded/fake generators, stubs, or fake services.
7. **Write unit tests:** verify rules and branches under deterministic conditions.
8. **Write contract/integration tests:** verify adapters and contracts against real dependencies or controlled environments.
9. **Check configuration safety:** ensure tests cannot call production accidentally and do not expose secrets.
10. **Monitor post-deployment:** watch environment errors, stability, and discrepancies between fakes and real systems.

You do not need to separate every dependency at once. Prioritize areas where variation causes flaky tests, carries high risk, or makes bug reproduction expensive.

## 11. Dependency Testability Review Checklist

Before completing design or reviewing a component, check:

- [ ] Business logic does not read system time in uncontrolled locations.
- [ ] Clocks are injected and can be fixed in tests.
- [ ] Business time zone and temporal data types are defined.
- [ ] Duration measurements use monotonic sources where appropriate.
- [ ] Randomness sources are controllable and seeds are saved when reproducibility is needed.
- [ ] Cryptographic randomness is not replaced by predictable generators in real environments.
- [ ] IDs or tokens can be generated via appropriate contracts when testing requires it.
- [ ] External services are accessed through ports/adapters with small contracts.
- [ ] Test doubles are selected purposefully and do not replace required integration evidence.
- [ ] Contract tests or integration tests exist for critical adapters.
- [ ] Timeouts, retries, errors, and side effects are tested per policy.
- [ ] Dependencies have explicit lifecycles and sharing scopes.
- [ ] Test configuration cannot accidentally call production endpoints.
- [ ] Logs and traces support diagnosis without exposing secrets or sensitive data.
- [ ] Reports clearly state which parts used fakes, sandboxes, and real services.

## 12. Conclusion

Separating dependencies on time, randomness, and external services makes tests more controllable, reproducible, and diagnosable. Business logic should receive external capabilities through explicit parameters or contracts; application configuration selects real implementations while tests use fixed clocks, seeded generators, or suitable fakes/stubs.

Substituting dependencies in unit tests must go hand in hand with contract tests and integration tests at critical boundaries. Calendar clocks must be distinguished from duration clocks; fixed seeds belong strictly to reproducible testing and never weaken security randomness; fakes must be cross-checked against real implementations. Good design lets tests control variation while still providing valid evidence of how the system behaves when integrated.
