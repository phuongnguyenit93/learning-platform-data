# Verifying That Entities and Use Cases Can Run Independently of Frameworks and Databases

## Objectives

After this lesson, learners can:

- Determine whether entities and use cases depend on frameworks or databases.
- Prove that domain/application layers can compile and be tested using plain Java and ports.
- Use fakes to test use cases without starting Spring or a database.
- Use architecture tests to prevent outward-pointing dependencies from reappearing.
- Distinguish evidence of core independence from adapter and full-application testing.

## 1. What Does "Independent" Mean?

In Clean Architecture, entities and use cases represent the core policies. They do not need to know whether the application runs on Spring, uses PostgreSQL, or calls external services over HTTP.

An independent entity/use case must satisfy these conditions:

1. Core source code depends only on Java and abstractions owned by the domain/application layers.
2. It requires no framework annotations, base classes, lifecycles, or containers to instantiate and execute.
3. It does not open connections, execute SQL queries, or read security contexts directly.
4. It can be tested by instantiating objects, passing dependencies via constructors, and using fakes for output ports.
5. Frameworks and databases appear only in adapters and the composition root.

This does not mean the entire application avoids frameworks. Spring Data, JDBC, ORMs, and HTTP clients can still be used in the outer ring; they implement the ports defined by the application layer.

## 2. Identifying Dependencies That Compromise Core Independence

Signs to inspect in entities/use cases:

| Sign | Why It Is Concerning | How to Address |
| --- | --- | --- |
| `@Entity`, `@MappedSuperclass`, `EntityManager` in domain | Domain becomes coupled to ORM mapping/lifecycle | Create a persistence model in the adapter and a mapper to domain |
| `JpaRepository`, `JdbcTemplate`, `DataSource` in use case | Policy depends on concrete persistence | Define a repository port in the application layer |
| `@Transactional`, `@Service` required for the use case to run | Use case needs a container/framework to execute | Keep use case a plain class; configure transactions in adapter/wiring |
| `RestClient`, `WebClient`, `HttpClient` in use case | Policy knows concrete protocol and client | Define an output port and implement an HTTP adapter |
| `SecurityContextHolder`, `HttpServletRequest` in domain/application | Policy depends on request lifecycle/security framework | Have the adapter map authenticated identity to an `ActorContext` |
| Static service locator or direct environment reads | Dependencies are hidden and hard to swap in tests | Inject dependencies via constructor |

Do not judge solely by package names. An `OrderRepository` interface owned by the application layer can be a valid port; a Spring Data repository is a concrete adapter. Check which layer owns the abstraction and inspect actual import directions.

## 3. Example of a Plain-Java Entity

Suppose an order can only be confirmed while in the `DRAFT` status. The entity enforces the invariant and knows nothing about persistence:

~~~java
// domain/Order.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public final class Order {
    public enum Status { DRAFT, CONFIRMED }

    private final String id;
    private final long totalMinor;
    private Status status;
    private Instant confirmedAt;

    public Order(String id, long totalMinor) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("ORDER_ID_REQUIRED");
        }
        if (totalMinor <= 0) {
            throw new IllegalArgumentException("ORDER_TOTAL_MUST_BE_POSITIVE");
        }
        this.id = id;
        this.totalMinor = totalMinor;
        this.status = Status.DRAFT;
    }

    private Order(
        String id, long totalMinor, Status status, Instant confirmedAt
    ) {
        if (id == null || id.isBlank() || totalMinor <= 0) {
            throw new IllegalArgumentException("INVALID_ORDER_DATA");
        }
        this.id = id;
        this.totalMinor = totalMinor;
        this.status = Objects.requireNonNull(status);
        if ((status == Status.CONFIRMED) != (confirmedAt != null)) {
            throw new IllegalArgumentException("INVALID_CONFIRMATION_STATE");
        }
        this.confirmedAt = confirmedAt;
    }

    public static Order reconstitute(
        String id, long totalMinor, Status status, Instant confirmedAt
    ) {
        return new Order(id, totalMinor, status, confirmedAt);
    }

    public void confirm(Instant now) {
        Objects.requireNonNull(now, "confirmation time");
        if (status != Status.DRAFT) {
            throw new IllegalStateException("ORDER_NOT_DRAFT");
        }
        status = Status.CONFIRMED;
        confirmedAt = now;
    }

    public String id() { return id; }
    public long totalMinor() { return totalMinor; }
    public Status status() { return status; }
    public Instant confirmedAt() { return confirmedAt; }
}
~~~

There are no `@Entity`, `@Column`, `@Transactional`, or `EntityManager` references. The entity can be instantiated and tested with JUnit without a Spring context or database.

~~~java
import example.domain.Order;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    @Test
    void confirmsDraftOrder() {
        var order = new Order("order-7", 250_000);
        var now = Instant.parse("2026-12-10T10:00:00Z");

        order.confirm(now);

        assertEquals(Order.Status.CONFIRMED, order.status());
        assertEquals(now, order.confirmedAt());
    }

    @Test
    void rejectsConfirmationTwice() {
        var order = new Order("order-7", 250_000);
        order.confirm(Instant.EPOCH);

        assertThrows(
            IllegalStateException.class,
            () -> order.confirm(Instant.EPOCH.plusSeconds(1))
        );
    }

    @Test
    void rejectsNonPositiveTotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new Order("order-7", 0)
        );
    }
}
~~~

## 4. Independent Use Cases via Output Ports

The application layer defines the contract for reading and writing orders. The port expresses the needs of the use case rather than mirroring an ORM API:

~~~java
// application/OrderStore.java
package example.application;

import example.domain.Order;
import java.util.Optional;

public interface OrderStore {
    Optional<Order> findById(String orderId);
    void save(Order order);
}

// application/ConfirmOrderCommand.java
package example.application;

public record ConfirmOrderCommand(String orderId) {}

// application/ConfirmOrderResult.java
package example.application;

public sealed interface ConfirmOrderResult
    permits ConfirmOrderResult.Confirmed,
            ConfirmOrderResult.NotFound,
            ConfirmOrderResult.AlreadyConfirmed {
    record Confirmed(String orderId) implements ConfirmOrderResult {}
    record NotFound() implements ConfirmOrderResult {}
    record AlreadyConfirmed() implements ConfirmOrderResult {}
}
~~~

The use case receives the port and `Clock` through its constructor. It does not instantiate repositories, read environment variables, or invoke static contexts:

~~~java
// application/ConfirmOrderUseCase.java
package example.application;

import example.domain.Order;
import java.time.Clock;
import java.util.Objects;

public final class ConfirmOrderUseCase {
    private final OrderStore orders;
    private final Clock clock;

    public ConfirmOrderUseCase(OrderStore orders, Clock clock) {
        this.orders = Objects.requireNonNull(orders);
        this.clock = Objects.requireNonNull(clock);
    }

    public ConfirmOrderResult execute(ConfirmOrderCommand command) {
        var found = orders.findById(command.orderId());
        if (found.isEmpty()) return new ConfirmOrderResult.NotFound();

        Order order = found.orElseThrow();
        if (order.status() != Order.Status.DRAFT) {
            return new ConfirmOrderResult.AlreadyConfirmed();
        }

        order.confirm(clock.instant());
        orders.save(order);
        return new ConfirmOrderResult.Confirmed(order.id());
    }
}
~~~

### Use-Case Tests Without a Database

A fake `OrderStore` stores objects in memory. Tests call the use case directly and verify both the result and side effects:

~~~java
import example.application.*;
import example.domain.Order;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ConfirmOrderUseCaseTest {
    static final class FakeOrderStore implements OrderStore {
        final Map<String, Order> data = new HashMap<>();
        int saves;

        @Override
        public Optional<Order> findById(String id) {
            return Optional.ofNullable(data.get(id));
        }

        @Override
        public void save(Order order) {
            saves++;
            data.put(order.id(), order);
        }
    }

    private ConfirmOrderUseCase newUseCase(FakeOrderStore store) {
        return new ConfirmOrderUseCase(
            store,
            Clock.fixed(
                Instant.parse("2026-12-10T10:00:00Z"), ZoneOffset.UTC
            )
        );
    }

    @Test
    void confirmsAndSavesDraftOrder() {
        var store = new FakeOrderStore();
        store.data.put("order-7", new Order("order-7", 250_000));
        var useCase = newUseCase(store);

        var result = useCase.execute(new ConfirmOrderCommand("order-7"));

        assertEquals(
            new ConfirmOrderResult.Confirmed("order-7"), result
        );
        assertEquals(1, store.saves);
        assertEquals(
            Order.Status.CONFIRMED, store.data.get("order-7").status()
        );
    }

    @Test
    void missingOrderDoesNotWrite() {
        var store = new FakeOrderStore();
        var useCase = newUseCase(store);

        var result = useCase.execute(new ConfirmOrderCommand("missing"));

        assertEquals(new ConfirmOrderResult.NotFound(), result);
        assertEquals(0, store.saves);
    }

    @Test
    void alreadyConfirmedOrderDoesNotWriteAgain() {
        var store = new FakeOrderStore();
        var order = new Order("order-7", 250_000);
        order.confirm(Instant.EPOCH);
        store.data.put(order.id(), order);
        var useCase = newUseCase(store);

        var result = useCase.execute(new ConfirmOrderCommand("order-7"));

        assertEquals(new ConfirmOrderResult.AlreadyConfirmed(), result);
        assertEquals(0, store.saves);
    }
}
~~~

If this test suite runs in plain JUnit without `@SpringBootTest`, `@DataJpaTest`, a datasource, or test containers, that is concrete evidence that entities and use cases can execute independently of databases and frameworks. JUnit is only a test-scope dependency, not a runtime dependency of the core.

## 5. Keeping Frameworks in Adapters

The persistence adapter implements `OrderStore`. JPA/JDBC can be used here to convert persistence rows into domain objects. The mapper calls `Order.reconstitute(...)` to restore saved state through a domain factory rather than letting the ORM mutate fields directly:

~~~java
// adapter/persistence/JpaOrderStore.java
package example.adapter.persistence;

import example.application.OrderStore;
import example.domain.Order;
import java.util.Optional;

public final class JpaOrderStore implements OrderStore {
    private final SpringDataOrderRepository repository;

    public JpaOrderStore(SpringDataOrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<Order> findById(String id) {
        return repository.findById(id).map(OrderMapper::toDomain);
    }

    @Override
    public void save(Order order) {
        repository.save(OrderMapper.toRow(order));
    }
}
~~~

`SpringDataOrderRepository`, `OrderRow`, and `OrderMapper` belong to the adapter; they must not be imported back into domain or application. Adapter tests verify mapping, SQL, and transactions separately. Use-case tests do not need to know this adapter exists.

The composition root wires concrete implementations:

~~~java
@Configuration
class OrderConfiguration {
    @Bean
    ConfirmOrderUseCase confirmOrderUseCase(
        OrderStore orders, Clock clock
    ) {
        return new ConfirmOrderUseCase(orders, clock);
    }
}
~~~

The composition root may depend on Spring because it sits in the outer ring. What must be preserved is that `ConfirmOrderUseCase` can still be instantiated with `new` and executed without a container.

## 6. Verifying Dependencies with ArchUnit

Unit tests prove independent execution; architecture tests guard source code so forbidden dependencies do not creep back in. Example prohibiting domain/application from depending on ORM, Spring, JDBC, and HTTP clients:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "example")
class CoreIndependenceTest {
    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule domainIsFrameworkFree =
        noClasses()
            .that().resideInAPackage("example.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "example.application..",
                "example.adapter..",
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "java.sql.."
            );

    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule applicationIsIndependent =
        noClasses()
            .that().resideInAPackage("example.application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "example.adapter..",
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "java.sql..",
                "java.net.http.."
            );
}
~~~

Adjust package patterns to match your actual project. If the application layer needs a utility library, evaluate whether it pulls framework/runtime dependencies into the core before whitelisting it. Do not use overly broad rules or ignore entire packages just to make tests pass.

## 7. Structuring Modules to Prove Independence at Build Time

A multi-module layout can express dependency direction directly in the build:

~~~text
domain/
  src/main/java/...
application/
  src/main/java/...
adapter-persistence/
  src/main/java/...
bootstrap/
  src/main/java/...
~~~

| Module | Allowed Dependencies | Forbidden Dependencies |
| --- | --- | --- |
| `domain` | JDK | application, adapters, Spring, ORM |
| `application` | domain, JDK | adapters, Spring, ORM, JDBC |
| `adapter-persistence` | application, domain, JDBC/ORM | — |
| `bootstrap` | application and adapters to wire | — |

Gradle dependency example:

~~~groovy
// application/build.gradle
plugins { id 'java-library' }
dependencies {
    api project(':domain')
    testImplementation 'org.junit.jupiter:junit-jupiter'
}

// adapter-persistence/build.gradle
plugins { id 'java-library' }
dependencies {
    implementation project(':application')
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
}
~~~

If `application` requires Spring/JDBC to compile, the build dependency graph immediately proves the core is not yet independent. Separating modules creates a stronger barrier than package conventions alone: an adapter cannot be accidentally imported if the build prevents `application` from seeing the adapter module.

## 8. Evidence Matrix and Limitations

| Check | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Domain unit test | Entities run and enforce invariants in plain Java | Database mapping |
| Use-case unit test with fake | Policies run without Spring or a database | SQL, transactions, or HTTP |
| ArchUnit | No bytecode dependencies on forbidden groups | Correctness of business logic in use cases |
| Module build | Compile-time dependencies between modules point in the right direction | Production runtime configuration |
| Adapter integration test | ORM/JDBC mapping, queries, and transactions | Core independence if only this test runs |
| End-to-end | Wiring and behavior of the integrated flow | Every invariant or every dependency direction |

Do not substitute one test type for another. An application can have passing integration tests while its domain remains coupled to JPA; conversely, the core can be independent while SQL adapters still contain bugs.

## 9. Review Checklist

- [ ] Entities have no ORM annotations, base classes, or lifecycles.
- [ ] Use cases do not import Spring, JDBC, ORM, HTTP clients, or security contexts.
- [ ] Output ports are defined in the application layer and describe only the use case's needs.
- [ ] Dependencies are passed via constructors; no service locator or static context is used.
- [ ] Domain and use-case tests run without starting a framework or database.
- [ ] Fakes verify both results and important side effects.
- [ ] ArchUnit or module builds prevent outward dependencies.
- [ ] Separate adapter integration tests verify persistence and framework mapping.

## Key Takeaway

**The strongest verification combines running entities and use cases independently with locking dependency direction via architecture tests or module boundaries.** The domain protects invariants; use cases orchestrate through ports; only adapters know about frameworks and databases.

When core unit tests can run in plain Java without a container or database, the team has evidence that business policies are not tied to implementation technologies. Adapters still need separate integration tests to prove the connections work properly.
