# Evaluating the Pragmatism of Framework Annotations in the Core and Recording Consequences

Framework annotations can make application configuration concise, but placing them in the domain or use cases forces core code to know about the framework and how it executes those annotations. This is an architectural trade-off, not an absolute prohibition. With Clean Architecture, evaluate practical benefits, dependency scope, and cost of change; then record the decision and its consequences so the team can revisit it when context changes.

## 1. Understand What Kind of Dependency Annotations Introduce

Annotations may look like simple metadata, but they often bring compile-time or runtime dependencies:

| Annotation | Impact when placed in the core | Consequences to consider |
| --- | --- | --- |
| `@Component`, `@Service` | Core depends on Spring for component scanning and bean creation | Harder to instantiate use cases standalone; wiring is tied to the framework |
| `@Transactional` | Core depends on Spring or Jakarta transaction mechanisms | Transactions are applied via proxy/configuration; behavior can be invisible in unit tests |
| `@Entity`, `@OneToMany` | Domain depends on JPA and persistence lifecycles | Business model is shaped by lazy loading, mapping, and ORM constructor requirements |
| `@JsonProperty`, `@JsonIgnore` | Domain depends on serialization library | JSON contract and business policies easily get mixed |
| `@Valid`, `@NotNull` | Core depends on Bean Validation or how the framework triggers validation | Rules may run only when entering through the right adapter; direct calls are not guaranteed to be checked |

Distinguish pure Java annotations like `@Override` from framework annotations. `@Override` does not pull a framework into the core. By contrast, a Spring annotation usually requires the corresponding library to compile, and its effect depends on a container, proxies, or metadata scanning.

## 2. Evaluate by Benefits and Costs

Before adding an annotation to domain or application, answer these questions:

1. What concrete problem does the annotation solve: reducing wiring, opening a transaction, mapping data, or validating input?
2. Can the annotation be placed in an adapter or the composition root while preserving behavior?
3. Does the core need to compile and run independently of the framework?
4. Does the annotation trigger implicit behavior via proxies, reflection, classpath scanning, or runtime configuration?
5. When changing frameworks or versions, how many core classes must be edited and retested?
6. Does the team have sufficient integration tests to verify that the framework actually applies the annotation as expected?

A decision may be reasonable in a small Spring monolith where the team is committed to Spring long-term and prioritizes delivery speed. That same decision may not fit a reusable domain library, multi-adapter systems, or systems needing framework replacement. What matters is knowing clearly which dependencies the core is accepting and why.

## 3. Comparing Two Ways to Place Annotations

Example with `@Transactional` directly on a use case:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ConfirmOrderService {
    private final OrderRepository orders;
    private final EventOutbox outbox;

    ConfirmOrderService(OrderRepository orders, EventOutbox outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void execute(OrderId id) {
        Order order = orders.findById(id).orElseThrow();
        OrderConfirmed event = order.confirm();
        orders.save(order);
        outbox.append(event);
    }
}
```

The upside is readability and minimal configuration code. In return, the application class must compile with Spring; whether the transaction takes effect depends on managed beans and calls going through a proxy. With default proxies, self-invocation (one method on the same object calling another `@Transactional` method) typically bypasses the proxy and does not open a transaction as expected. Unit tests instantiating `new ConfirmOrderService(...)` also do not activate transactions.

Another option is keeping the use case in plain Java while applying transactions in an outer layer using a decorator:

```java
interface ConfirmOrderUseCase {
    void execute(OrderId id);
}

final class ConfirmOrderService implements ConfirmOrderUseCase {
    private final OrderRepository orders;
    private final EventOutbox outbox;

    ConfirmOrderService(OrderRepository orders, EventOutbox outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    public void execute(OrderId id) {
        Order order = orders.findById(id).orElseThrow();
        OrderConfirmed event = order.confirm();
        orders.save(order);
        outbox.append(event);
    }
}
```

The decorator belongs to the adapter/framework layer:

```java
import org.springframework.transaction.annotation.Transactional;

class TransactionalConfirmOrder implements ConfirmOrderUseCase {
    private final ConfirmOrderUseCase delegate;

    TransactionalConfirmOrder(ConfirmOrderUseCase delegate) {
        this.delegate = delegate;
    }

    @Override
    @Transactional
    public void execute(OrderId id) {
        delegate.execute(id);
    }
}
```

The composition root registers `ConfirmOrderService` and wraps it with `TransactionalConfirmOrder`. Then the use case needs no Spring imports, while transactions are still managed by an outer adapter. Ensure calls pass through the Spring-managed bean proxy and the transaction manager is properly configured. If you prefer not to use a decorator, you can declare a `TransactionBoundary` port so the use case requests transactions explicitly; that option adds an abstraction and should be used when transactions are a critical part of the application contract.

## 4. Keep Persistence and Serialization Annotations Out of Domain

For `@Entity` or `@JsonProperty`, models can usually be separated by boundary:

```java
// Domain: no ORM or JSON annotations
record Customer(CustomerId id, Email email, DisplayName name) {}

// Persistence adapter
@Entity
@Table(name = "customers")
class CustomerRow {
    @Id
    UUID id;
    String email;
    String displayName;
}

// HTTP adapter
record CustomerResponse(String id, String email, String displayName) {}
```

The persistence adapter maps `CustomerRow` to `Customer`; the presenter or controller maps the domain/output model to `CustomerResponse`. This introduces additional mappers and data types, but keeps database schemas and JSON contracts independent of the business model. If the data is simple and changes together, sharing a model may be acceptable; note that changing the schema or serializer will directly affect the core.

## 5. Test to Clarify the Decision

Unit tests should instantiate the use case via its constructor and fake ports. This proves business rules run without Spring:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

// The fakes below implement the application ports.
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    InMemoryOrderRepository(Order initial) { data.put(initial.id(), initial); }

    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }

    public void save(Order order) { data.put(order.id(), order); }
}

final class InMemoryEventOutbox implements EventOutbox {
    private final List<OrderConfirmed> recorded = new ArrayList<>();
    public void append(OrderConfirmed event) { recorded.add(event); }
    List<OrderConfirmed> events() { return List.copyOf(recorded); }
}

final class OrderFixture {
    static Order draftWithOneLine(OrderId id) {
        var order = new Order(id);
        order.addLine(new OrderLine(
            "BOOK-1", 1, new Money(new BigDecimal("50000"), "VND")
        ));
        return order;
    }
}

class ConfirmOrderServiceTest {
    @Test
    void confirms_order_without_framework_container() {
        var id = new OrderId(java.util.UUID.randomUUID());
        var order = OrderFixture.draftWithOneLine(id);
        var repository = new InMemoryOrderRepository(order);
        var outbox = new InMemoryEventOutbox();
        var useCase = new ConfirmOrderService(repository, outbox);

        useCase.execute(id);

        assertEquals(OrderStatus.CONFIRMED, repository.findById(id).orElseThrow().status());
        assertEquals(1, outbox.events().size());
    }
}
```

`OrderFixture`, `InMemoryOrderRepository`, and `InMemoryEventOutbox` are test fixtures/fakes defined in the test source set. A mocking framework is unnecessary when simple fakes suffice to express the contract.

ArchUnit can be used to block framework dependencies in core packages:

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class CoreDependencyTest {
    @ArchTest
    static final ArchRule domain_and_application_do_not_depend_on_frameworks =
        noClasses()
            .that().resideInAnyPackage("..domain..", "..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "com.fasterxml.jackson.."
            );
}
```

If the team decides to keep a Spring annotation in application, do not exempt the entire package. Narrow the exception to the specific class or annotation type, record an ADR reference, and add an integration test confirming actual proxy/transaction behavior. For example, a transaction test should trigger an error after writing data, then read in a new transaction to confirm both the data and outbox rolled back. Unit tests calling objects directly cannot prove Spring transactions work.

## 6. Record the Decision and Consequences in an ADR

When accepting a framework annotation in the core, record at minimum:

| ADR section | What to record |
| --- | --- |
| Context | Actual problem and reason the annotation is needed |
| Decision | Which annotations are permitted, in which packages/classes, and who owns them |
| Alternatives | Wiring in the composition root, decorators, ports, or separate mappers |
| Positive consequences | Less configuration, leveraging framework mechanics, delivery speed |
| Negative consequences | Compile-time dependencies, runtime magic, proxies, harder framework swaps or standalone tests |
| Guardrails | ArchUnit rules, integration tests, allowlist scope, and reviews |
| Revisit trigger | Extracting a domain library, adding adapters, swapping frameworks, or upgrade costs crossing a threshold |

Short decision example:

```text
ADR-014: Allow @Transactional on application facade

Context: Use cases writing Order and Outbox require the same transaction.
Decision: The annotation may only be placed on facades in the adapter layer.
Alternatives: TransactionBoundary port or explicitly configured decorators.
Positive: Leverages the existing Spring transaction manager.
Negative: Runtime depends on Spring proxies and configuration.
Guardrails: Domain/application services do not import Spring; integration tests
           confirm Order and Outbox roll back when outbox append fails.
Revisit: When extracting the application core into a framework-independent library.
```

An ADR records not only the choice but also the price paid. When the system changes, the team can compare old decisions against the new context instead of letting annotations spread out of habit.

## 7. Checklist Before Accepting Annotations in the Core

- The annotation solves a concrete problem with measurable benefit.
- Placing the annotation in an adapter or composition root was considered.
- Accompanying compile-time, runtime, proxy, and reflection dependencies are understood.
- Core unit tests still run via direct instantiation when that is an architectural goal.
- Integration tests verify framework behavior that unit tests cannot prove.
- Exceptions have a narrow scope, are enforced automatically, and are recorded in an ADR.
- Revisit conditions exist when module boundaries, frameworks, or deployment requirements change.

Clean Architecture does not demand eliminating every annotation at all costs. It asks the team to understand dependencies and place them at deliberate boundaries. An annotation in the core can be a pragmatic choice if the benefit is clear, scope is limited, consequences are documented, and tests protect the decision.
