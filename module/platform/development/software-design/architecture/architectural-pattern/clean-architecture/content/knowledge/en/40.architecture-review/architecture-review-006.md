# Checking Behavior and Contract Coverage with Appropriate Test Layers

A system can reach 90% line coverage and still process business rules incorrectly, return incompatible responses, or depend backward on a framework. Therefore, an architecture review needs to examine **which behaviors have been verified, which contracts are protected, and whether each check is running at the appropriate layer**.

In Clean Architecture, each layer has a distinct testing responsibility: domain tests protect invariants; application tests verify use cases through ports; adapter integration tests verify databases or external services; contract tests protect API/message/port semantics; architecture tests guard dependency direction; end-to-end tests verify a few critical cross-system journeys.

This lesson belongs to the **Architecture Review** chapter of the Clean Architecture module. The goal is to build a coverage matrix from requirements to tests, choose the right test type for each risk, read coverage gaps, and avoid relying on a single coverage number to judge quality.

## 1. Distinguishing Behavior Coverage from Contract Coverage

**Behavior coverage** answers: have important business outcomes, states, validation rules, and error cases been verified?

For example, in an order-placement use case:

- A valid order is created with the exact total amount.
- An order with no line items is rejected.
- Zero quantity or negative prices are not accepted.
- Resubmitting the same command does not create duplicate orders if the contract requires idempotency.
- Persistence failures are never reported as success.

**Contract coverage** answers: do components conform to the exact interfaces and semantics that other components rely on?

Contracts may include:

- Input/output ports between application and adapters.
- HTTP APIs: routes, status codes, fields, validation, and error shapes.
- Events/messages: schemas, versions, keys, and semantics.
- Persistence: save/find, transactions, uniqueness, and not-found behavior.
- Architecture rules: domain/application do not depend on adapters or frameworks.

Behavior can pass in unit tests while the API contract is still broken. Conversely, two classes may compile against the same interface while the adapter still violates semantics—for example, a save method returning before the transaction commits or a search query omitting records.

## 2. Build a Coverage Matrix Before Choosing Tests

Do not start by asking "how many tests do we need?" List risky behaviors and contracts first, then map each item to the appropriate test layer.

Example for an Order module:

| Requirement / Risk | Related Contract | Appropriate Test Layer | Expected Evidence |
| --- | --- | --- | --- |
| Order must have at least one line item | `Order` invariant | Domain unit test | Rejects empty list |
| Total is calculated from quantity and unit price | Domain rule | Domain unit test | Exact result without floating-point arithmetic |
| Use case persists valid orders | `OrderStore` output port | Application unit test | Saves exact aggregate and returns exact ID |
| Repository saves and reads back | Persistence port/schema | Adapter integration/contract test | Round-trip against a real database |
| Existing API still returns `orderId` and published status | HTTP contract | API/provider contract test | Response remains compatible with consumers |
| `OrderPlaced` event has compatible schema | Message contract | Consumer/provider contract test | Consumers can parse emitted payloads |
| Domain does not import JPA/Spring | Dependency Rule | Architecture test | Build fails if an invalid dependency exists |
| Customer places an order over HTTP | Cross-system journey | Selective E2E test | Request creates the order and returns the right response |

This matrix exposes areas with no evidence. It also prevents duplicating multiple tests that verify the same implementation detail while leaving a critical contract untested.

## 3. Domain Unit Tests Protect Invariants

The domain should be testable without starting a web framework, ORM, or database. Tests focus on business outcomes, boundary values, and state transitions.

For example, placing an order requires at least one line item; quantity must be positive; unit price must be non-negative.

`OrderLine.java`:

```java
package com.example.orders.domain;

import java.math.BigDecimal;
import java.util.Objects;

public record OrderLine(
        String sku, int quantity, BigDecimal unitPrice) {
    public OrderLine {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(unitPrice);
        if (sku.isBlank() || quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("INVALID_ORDER_LINE");
        }
    }

    public BigDecimal subtotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

`Order.java`:

```java
package com.example.orders.domain;

import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record Order(
        UUID id, String customerId, List<OrderLine> lines) {
    public Order {
        Objects.requireNonNull(id);
        Objects.requireNonNull(customerId);
        lines = List.copyOf(lines);
        if (customerId.isBlank() || lines.isEmpty()) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
    }

    public BigDecimal total() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

Place tests in the same domain package to verify the model's public behavior:

```java
package com.example.orders.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderTest {
    private static final UUID ORDER_ID =
            UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");

    @Test
    void calculatesTotalFromValidatedLines() {
        var order = new Order(
                ORDER_ID,
                "customer-7",
                List.of(
                        new OrderLine("keyboard", 2, new BigDecimal("25.00")),
                        new OrderLine("mouse", 1, new BigDecimal("10.00"))));

        assertEquals(new BigDecimal("60.00"), order.total());
    }

    @Test
    void rejectsOrderWithoutLines() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Order(ORDER_ID, "customer-7", List.of()));
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new OrderLine("keyboard", 0, new BigDecimal("25.00")));
    }
}
```

These three tests cover one valid outcome and two critical invariants. During review, ask what other boundary values could break policies: zero price, blank SKU, mismatched currencies, overflow, rounding, or invalid state transitions. Add only cases meaningful to the domain.

Do not inspect private fields or call internal methods merely to boost coverage. Tests should fail when business behavior breaks, not when refactoring changes internal implementation while preserving the contract.

## 4. Application Tests Verify Use Cases Through Ports

The application layer orchestrates the domain and output ports. Use-case unit tests should use fakes or stubs for ports to verify outcomes without starting a database or framework.

Port owned by application:

```java
package com.example.orders.application.port.out;

import com.example.orders.domain.Order;
import java.util.Optional;
import java.util.UUID;

public interface OrderStore {
    void save(Order order);
    Optional<Order> findById(UUID id);
}
```

Command and use case:

In Java source code, place these two public types in two separate files: `PlaceOrderCommand.java` and `PlaceOrder.java`.

```java
package com.example.orders.application;

import com.example.orders.application.port.out.OrderStore;
import com.example.orders.domain.Order;
import com.example.orders.domain.OrderLine;

import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId, String customerId, List<OrderLine> lines) {}

public final class PlaceOrder {
    private final OrderStore orders;

    public PlaceOrder(OrderStore orders) {
        this.orders = orders;
    }

    public UUID handle(PlaceOrderCommand command) {
        var order = new Order(
                command.orderId(), command.customerId(), command.lines());
        orders.save(order);
        return order.id();
    }
}
```

In-memory fake storing aggregates:

```java
package com.example.orders.application;

import com.example.orders.application.port.out.OrderStore;
import com.example.orders.domain.Order;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

final class InMemoryOrderStore implements OrderStore {
    private final Map<UUID, Order> data = new HashMap<>();

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(UUID id) {
        return Optional.ofNullable(data.get(id));
    }
}
```

Use-case test:

```java
package com.example.orders.application;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.orders.domain.OrderLine;
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PlaceOrderTest {
    @Test
    void storesOrderAndReturnsItsId() {
        var store = new InMemoryOrderStore();
        var useCase = new PlaceOrder(store);
        var id = UUID.fromString(
                "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb");
        var command = new PlaceOrderCommand(
                id,
                "customer-7",
                List.of(new OrderLine(
                        "keyboard", 2, new BigDecimal("25.00"))));

        var result = useCase.handle(command);

        assertEquals(id, result);
        var saved = store.findById(id).orElseThrow();
        assertEquals("customer-7", saved.customerId());
        assertEquals(new BigDecimal("50.00"), saved.total());
    }
}
```

This test verifies the use-case outcome and data passed through the port. If the use case also involves idempotency, authorization, event publication, or transaction boundaries, add tests for those contracts. For instance, resubmitting the same command must produce a deterministic outcome per the idempotency policy; do not merely verify that a save method was invoked once during a single run.

Fakes are well suited for testing application policies. They do not prove that a JDBC/JPA adapter executes queries, constraints, or transactions properly.

## 5. Adapter Integration Tests Verify Infrastructure Details

Adapters translate between internal models and external technologies. Common bugs include:

- Mappers dropping fields or altering precision.
- Queries filtering the wrong status or mishandling pagination.
- Transactions failing to span the right operations.
- Constraints/unique indexes diverging from domain assumptions.
- Serialization or encoding altering data.

Use integration tests against a disposable/container database or a compatible test database. Run the application's real migrations; do not replace the entire database with mocks.

Example inside a test class configured with an `OrderStore` adapter against a test database:

```java
@Test
void persistsAndRestoresOrder() {
    var id = UUID.fromString(
            "cccccccc-cccc-cccc-cccc-cccccccccccc");
    var order = new Order(
            id,
            "customer-9",
            List.of(new OrderLine(
                    "monitor", 1, new BigDecimal("199.90"))));

    orderStore.save(order);

    var restored = orderStore.findById(id).orElseThrow();
    assertEquals(order, restored);
}
```

Test setup must wire the adapter to a real database, apply migrations, and clean data between tests. Add cases for not found, duplicate IDs, rollback on error, and round-trips with boundary values. If an adapter supports multiple databases, run the contract suite against each supported implementation or dialect.

### 5.1. Reusing Port Contract Tests

When multiple adapters implement `OrderStore`, define a shared suite of contract tests. Each adapter runs the same scenarios: save/find, not found, duplicate handling, update semantics, and transactions. This verifies **the behavior of the abstraction**, not merely that a class implements `OrderStore`.

Do not force adapters with different semantics into a shared port. If an adapter cannot fulfill the contract without faking incorrect behavior, revisit the port or capability rather than loosening tests to make them pass.

## 6. API and Message Contract Tests Protect Consumers

A controller test that only checks whether a Java method was called is insufficient to protect the contract seen by clients. Verify serialization, status codes, error shapes, headers, and schemas/versions.

Example published API response:

```json
{
  "orderId": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
  "status": "ACCEPTED"
}
```

Consumers may depend on the `orderId` field name, string type, and `ACCEPTED` status. Renaming it to `id`, returning a new enum, or changing the validation error structure can break clients even when the use case works properly.

Two complementary testing approaches exist:

- **Provider/API contract tests:** the API provider must return the published status codes, headers, bodies, and schemas. Test both success and error responses.
- **Consumer-driven contract tests:** consumers describe the interactions they actually rely on; the provider verifies those interactions remain satisfied. Useful when producers and consumers release independently.

For events/messages, check schema versions, required/optional fields, defaults, event keys, and semantics. Existing consumers must be able to read new payloads throughout the committed compatibility window. Test deserializing fixtures from supported versions; check for breaking changes before release.

Do not treat two Java DTOs compiling together as proof of contract compatibility. Runtime may use JSON, Avro, or Protobuf; test against actual wire representations and schema registry/serialization configurations.

## 7. Architecture Tests Protect the Dependency Rule

Architecture tests inspect dependency structure from bytecode. They answer questions like whether domain imports JPA, whether application depends on controllers or adapters, or whether one module calls internal packages of another module.

ArchUnit example:

```java
package com.example.orders.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.example.orders",
        importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domain_must_not_depend_on_outer_layers =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..application..",
                            "..adapters..",
                            "org.springframework..",
                            "jakarta.persistence..");

    @ArchTest
    static final ArchRule application_must_not_depend_on_adapters =
            noClasses()
                    .that().resideInAPackage("..application..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..adapters..",
                            "org.springframework..",
                            "jakarta.persistence..");
}
```

Adjust package patterns and framework namespaces to your project. Ensure `@AnalyzeClasses` scans the right production packages; if it scans the wrong package, tests may pass without protecting the target code.

Architecture tests do not verify runtime wiring, business outcomes, or database behavior. They complement unit, integration, and contract tests rather than replacing them.

## 8. End-to-End Tests Are Only for Critical Journeys

E2E tests verify multiple components working together through real entry points. For example: a client submits an order request, authentication is checked, the controller calls the use case, the adapter saves to the database, and the response matches the contract.

Reserve E2E tests for a handful of high-risk journeys:

- Placing an order succeeds and the order appears in the system.
- Payment or refund through a sandbox/test provider.
- Login/authorization flows spanning multiple modules.
- A critical event traveling through publisher, broker, and consumer.

Do not use E2E tests to check every domain boundary-value variation. Those cases run faster and are easier to diagnose in the domain/application layers. E2E tests are typically slow, environment-dependent, and prone to failing due to data or infrastructure issues.

A balanced test suite does not require a rigid ratio, but it should have many fast tests in domain/application, sufficient integration/contract tests for adapters, and just a few E2E tests guarding cross-system flows.

## 9. Evaluating Coverage Without Chasing Percentages

Line coverage and branch coverage help uncover unexecuted code, but they do not measure assertion quality or requirement coverage.

For instance, a test calling `placeOrder()` without asserting the result, state, or side effects still raises line coverage. An executed branch without output assertions likewise fails to prove behavior is correct.

During review, combine:

1. **Requirement/behavior traceability:** every critical invariant, state transition, and error case has a referencing test.
2. **Branch coverage:** business condition and error branches are executed.
3. **Boundary-value tests:** null, empty, quantity/money limits, overflow, and legacy data.
4. **Mutation testing (where appropriate):** alter conditions or calculations to see if tests catch the injected faults.
5. **Contract coverage:** APIs, events, and ports have provider, consumer, or adapter semantics tests.
6. **Architecture coverage:** dependency rules and module boundaries have automated tests.

Do not chase 100% line coverage at all costs. Prioritize high-impact areas: money, access control, idempotency, transactions, personal data, and API compatibility. Simple mapping code still needs tests when mapping mistakes can corrupt data; pure pass-through code with no policy may not need separate tests if already covered at the boundary.

## 10. Signs of an Imbalanced Test Suite

| Sign | Risk | How to Adjust |
| --- | --- | --- |
| Many E2E tests but few domain tests | Invariant bugs are hard to pinpoint; slow suite | Move policies to domain and test directly |
| Mocking every repository/adapter | Misses SQL, mapping, and transaction bugs | Add integration/contract tests with real infrastructure |
| High coverage but weak assertions | Tests execute code without verifying outcomes | Assert results, states, errors, and side effects |
| Tests coupled to method names/private fields | Small refactors break tests | Test behavior through public APIs |
| No API/event contract tests | Breaking changes reach consumers | Add schema/provider/consumer tests |
| No architecture tests | Misdirected dependencies accumulate | Automate the Dependency Rule |
| Flaky tests due to sleep/timing | Unreliable CI | Wait on conditions, fake clocks, or deterministic sync |
| Single test covering too many layers | Hard to isolate failure root cause | Separate unit, integration, contract, and E2E responsibilities |

## 11. Coverage Review Process

Follow this sequence during a review:

1. **Read use cases and policies:** list valid outcomes, invariants, state transitions, and errors.
2. **Identify boundaries:** input ports, output ports, APIs, events, persistence, and frameworks.
3. **Build the matrix:** map each behavior/contract to its test layer, owner, and evidence.
4. **Inspect domain/application:** verify tests do not boot infrastructure and assert business outcomes.
5. **Inspect adapters:** verify integration/contract tests use real dependencies or containers.
6. **Inspect consumers:** verify API/message contracts have fixtures/versions and backward compatibility.
7. **Inspect structure:** verify architecture tests scan the right packages and run in CI.
8. **Inspect E2E:** keep only critical, stable cross-system journeys.
9. **Evaluate gaps:** prioritize gaps by impact, failure likelihood, and post-release detectability.
10. **Record decisions:** document missing tests, accepted risks, and accountable owners.

When a test fails, its message should identify which contract was violated. For example, a test named **OrderStore contract: save then find must return same order** is far more actionable than a generic name like **repositoryWorks**.

## 12. Practice Exercises

**Exercise A — Behavior Matrix:** For the order placement use case, list at least six scenarios: valid order, empty order, zero quantity, negative price, duplicate command, and persistence error. Assign each scenario to domain, application, or integration tests.

**Exercise B — Port Contract:** Write a contract test for `OrderStore` covering save/find, not found, and duplicate ID. Run the suite against both the fake and the real database adapter; explain any difference that represents a contract violation.

**Exercise C — API Compatibility:** Create a legacy JSON response fixture. Write a test verifying field names, data types, status codes, and error responses after refactoring the controller.

**Exercise D — Architecture Rule:** Write ArchUnit rules prohibiting domain from depending on Spring/JPA and application from depending on adapters. Introduce a violating dependency on a test branch to prove the test catches it.

**Exercise E — Coverage Gap:** Pick a test with high line coverage but weak assertions. Strengthen the assertions or run mutation testing to prove the test catches faulty changes.

**Exercise F — E2E Selection:** Choose the three most critical product journeys. Explain why they require E2E tests and which cases should be pushed down to domain/application/adapter tests.

### Self-Check Questions

1. How does behavior coverage differ from contract coverage?
2. Why does high line coverage not prove policies are correct?
3. What kinds of invariants should domain unit tests verify?
4. What do application tests using fake ports prove?
5. Why can mock repositories not replace integration tests?
6. Which implementations should port contract tests run against?
7. Who do consumer-driven contract tests protect?
8. Which dependencies do architecture tests inspect, and what are their limits?
9. When are E2E tests needed?
10. Why should every boundary value not be tested via E2E?
11. How does mutation testing help evaluate assertion quality?
12. Which contracts must remain compatible during refactoring?
13. How do you detect a test suite that relies too heavily on mocks?
14. How does a behavior matrix help architecture reviews?
15. How do you prioritize testing gaps by risk?

## 13. Conclusion

**Checking behavior and contract coverage with appropriate test layers** means guarding each category of risk at the right boundary. Domain unit tests verify invariants; application tests verify use cases through ports; adapter integration tests verify persistence and integrations; API/message contract tests protect consumers; architecture tests preserve the Dependency Rule; E2E tests verify selected critical journeys.

Good reviews do not stop at line coverage percentages. Cross-check requirements against tests, inspect whether assertions prove outcomes, test adapters with appropriate infrastructure, and automate structural contracts. A clear coverage matrix shows the team what is already protected, which gaps remain, and which risks must be addressed before release.
