# Separating Test Fixtures from Implementation Packages

> **Chapter:** Refactoring an existing app  
> **Training module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Problem:** When refactoring a legacy Spring application into application modules, test fixtures often live inside `*.internal` alongside entities, repositories, and services. Cross-module tests reusing those fixtures accidentally create a **dependency on implementation details**, causing persistence changes or tighter module APIs to break suites en masse.  
> **Expected outcome:** Reorganize fixtures by **verification purpose**: contract fixtures use public module APIs; white-box fixtures serve only unit tests within the same module; specialized database/clock/gateway fixtures live in **test sources** with clear lifecycles and access rules. Combine `@ApplicationModuleTest`, `PublishedEvents`, database integration tests, and architecture gates to confirm changes do not weaken evidence.

## 1. Identify hidden coupling in legacy application test fixtures

Suppose the codebase has `orders` and `invoicing` modules. Tests create orders using an old helper:

~~~text
src/
├── main/java/com/example/shop/
│   ├── orders/
│   │   ├── OrderCommands.java
│   │   ├── OrderPlaced.java
│   │   └── internal/
│   │       ├── OrderApplicationService.java
│   │       ├── OrderEntity.java
│   │       └── OrderRepository.java
│   └── invoicing/
│       ├── InvoiceQueries.java
│       └── internal/OrderPlacedListener.java
└── test/java/com/example/shop/
    ├── orders/internal/
    │   └── LegacyOrderFixture.java
    └── invoicing/InvoiceFlowIT.java
~~~

The old helper calls the implementation directly:

~~~java
// src/test/java/com/example/shop/orders/internal/LegacyOrderFixture.java
package com.example.shop.orders.internal;

import java.util.UUID;

final class LegacyOrderFixture {

    private final OrderRepository repository;

    LegacyOrderFixture(OrderRepository repository) {
        this.repository = repository;
    }

    UUID insertedOrder(String customerCode) {
        UUID id = UUID.randomUUID();
        repository.save(new OrderEntity(id, customerCode));
        return id;
    }
}
~~~

The issue is **not** that all tests inside `orders.internal` are wrong. A unit test of repository behavior, entity mapping, or domain internals **has good reason** to touch package-private classes. The bug arises when other modules' integration/contract tests adopt that helper as their **standard** way to seed data:

- `invoicing` tests depend on `orders.internal.OrderRepository` or a fixture wrapping that repository.
- Data is inserted directly, **bypassing** `OrderCommands.place(...)` validation, domain events, and transaction boundaries.
- Refactoring JPA entities into a different aggregate breaks the fixture even when `orders`'s public contract did not change.
- Tests can pass even if `OrderPlaced` is never published, because the helper "created an order" outside the application service.
- Moving the fixture into `src/main/java` just so other modules can import it turns **test convenience** into public production surface.
- Keeping mutable entities or IDs in static fields makes parallel tests share corrupted state.

### Diagnosing from a single implementation change

~~~text
Change OrderEntity / OrderRepository
        |
        +--> Public OrderCommands stays intact
        |
        +--> LegacyOrderFixture fails to compile
        +--> InvoicingFlowIT fails to compile
        +--> Event/transaction tests never execute
~~~

This is a **regression caused by test implementation coupling**, not proof that the product is broken. Conversely, if removing internal fixtures makes an integration test **stop seeing events**, that can be real proof the scenario never went through the public workflow before.

### Dependency smell identification table

| Fixture symptom | Risk | Remedy |
| --- | --- | --- |
| Imports `orders.internal.OrderEntity` | White-box coupling | Restrict to unit tests owned by the module |
| Injects `OrderRepository` to seed integration | Bypasses public command/event | Use `OrderCommands` for normal business state |
| Constructor returns mutable JPA entity | Leaks persistence model | Return business ID / immutable test handle |
| Annotates helper with `@Component` in `src/main` | Leaks fixture into production runtime | Move to `src/test/java`, plain Java |
| Shares static UUID/code across tests | Cross-test collisions | Per-test UUID/correlation |
| Helper runs `deleteAll()` after tests | Races with async listeners/retries | Isolate fixtures and clean up by ownership |
| Test carries outer `@Transactional` | Can suppress `AFTER_COMMIT` | Separate real-commit tests from rollback tests |
| Fixture mocks event publisher in integration | Masks event dispatch | Use real Spring events in cross-module tests |

**Criterion:** If a test aims to prove *consumers in another module can use the orders API*, its fixture **must not need to know** `OrderEntity`, `OrderRepository`, or package `orders.internal`.

## 2. Place fixtures according to the type of evidence collected

A clean target layout for a Spring Modulith monolith:

~~~text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   ├── OrderCommands.java
│   │   ├── OrderQueries.java
│   │   ├── OrderPlaced.java
│   │   └── internal/...                 # Production implementation only
│   └── invoicing/
│       ├── InvoiceQueries.java
│       └── internal/...
└── test/java/
    ├── com/example/shoptest/fixtures/
    │   ├── AcceptedOrderFixture.java  # Plain Java, public API only
    │   └── AcceptedOrderFixtureTest.java
    └── com/example/shop/
        ├── orders/
        │   └── OrderModuleContractTest.java
        ├── orders/internal/
        │   └── OrderEntityMappingTest.java
        │       # White-box unit/slice, clearly owned
        └── InvoiceFlowIT.java          # Cross-module test
~~~

`com.example.shoptest.fixtures` is a **test helper package outside** the application base package `com.example.shop`; this placement also prevents module detection from seeing a direct `testing` sub-package on the test classpath and accidentally treating it as an application module. Fixtures are plain Java in `src/test/java`, not runtime components; do not annotate them with `@Component` for scanning—instantiate them with `new` in tests. Ensure the test source set/classpath includes these helpers when compiling tests that use them.

### Classify fixtures by boundary

| Test type | Helper location | Allowed dependencies | Must not depend on |
| --- | --- | --- | --- |
| `OrderEntity` unit test | `orders.internal` in test sources | Domain implementation under test | Other modules |
| `@DataJpaTest` repository slice | `orders.internal` or module-specific test support | Own module entities/repositories/DB mappings | Consumer module behavior |
| Producer contract `@ApplicationModuleTest` | `orders` test + `shoptest.fixtures` helpers | `OrderCommands`, `OrderQueries`, `OrderPlaced` | `OrderRepository` to fake production paths |
| Cross-module `@SpringBootTest` | Root integration test + `shoptest.fixtures` | Public APIs/events, test-controlled ports | `orders.internal`, `invoicing.internal` |
| DB migration/legacy corrupt-state test | Scoped test DB adapter | SQL/test schema, container | Seed helpers faking business flows |
| External API failure simulation | Test-specific gateway fake/wiring | Stable outbound ports, structured failures | Opening implementation packages to all tests |
| Reusable fixtures across Gradle subprojects | Dedicated `testFixtures` source set / test-support artifact | Permitted test APIs only | Packaging into production runtime |

**Do not misinterpret "separating fixtures from implementation packages" as banning all white-box tests.** The goal is **the right test type at the right boundary**. Repository tests can still sit in `orders.internal` to verify ORM mappings, while consumer integration tests must not import that internal helper.

### Distinguish source sets from package boundaries

- `src/test/java` keeps fixtures out of the main artifact under proper build conventions, yet **does not automatically stop** other tests from importing `internal` classes.
- Moving a helper to `shoptest.fixtures` while still importing `orders.internal` is just **package renaming**, not dependency separation.
- Putting fixtures into `src/main/java` for convenience is risky: test helpers can become unintended APIs or runtime dependencies.
- In multi-project Gradle builds, `java-test-fixtures` creates a separate test fixture variant; Maven can use test-jar/test-support modules. Apply this only when cross-project sharing is genuinely needed, and check dependency scopes so production artifacts never pull fixtures into runtime.
- Spring Modulith verifies **application modules in production code**; enforce test-fixture policies with a dedicated gate if you want to block test-only implementation dependencies.

## 3. Define the production contract that fixtures must go through

To free fixtures from JPA, first establish the **public path** that business scenarios actually follow. This example illustrates Java 17+, Spring Boot 3.x, and compatible Spring Modulith; the snippets form a consistent model while still needing matching dependencies, test DB, and migrations.

**`src/main/java/com/example/shop/ShopApplication.java`**

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

`@EnableAsync` illustrates async infrastructure used by Spring Modulith listeners in the example; projects may configure executors/async by other conventions. There is no need to pull `AcceptedOrderFixture` into application component scanning.

**`src/main/java/com/example/shop/orders/OrderCommands.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    UUID place(String customerCode);
}
~~~

**`src/main/java/com/example/shop/orders/OrderSnapshot.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderSnapshot(
        UUID orderId,
        String customerCode) {}
~~~

**`src/main/java/com/example/shop/orders/OrderQueries.java`**

~~~java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderSnapshot> find(UUID orderId);
}
~~~

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

The implementation remains hidden inside the module:

**`src/main/java/com/example/shop/orders/internal/OrderEntity.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_orders")
class OrderEntity {

    @Id
    private UUID id;

    @Column(nullable = false)
    private String customerCode;

    protected OrderEntity() {}

    OrderEntity(UUID id, String customerCode) {
        this.id = id;
        this.customerCode = customerCode;
    }

    UUID id() {
        return id;
    }

    String customerCode() {
        return customerCode;
    }
}
~~~

**`src/main/java/com/example/shop/orders/internal/OrderRepository.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {}
~~~

**`src/main/java/com/example/shop/orders/internal/OrderApplicationService.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.Optional;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.OrderQueries;
import com.example.shop.orders.OrderSnapshot;

@Service
class OrderApplicationService
        implements OrderCommands, OrderQueries {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Override
    @Transactional
    public UUID place(String customerCode) {
        if (customerCode == null || customerCode.isBlank()) {
            throw new IllegalArgumentException(
                    "customerCode is required");
        }

        UUID id = UUID.randomUUID();
        orders.save(new OrderEntity(id, customerCode));

        events.publishEvent(new OrderPlaced(id));
        return id;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<OrderSnapshot> find(UUID id) {
        return orders.findById(id)
                .map(row -> new OrderSnapshot(
                        row.id(), row.customerCode()));
    }
}
~~~

**The real business path:** `OrderCommands.place` runs validation, persistence, event publication, and the transaction interceptor. A good fixture **never bypasses** this path by constructing `OrderEntity` and calling the repository directly.

### Why does the command return the ID?

`orders.place` generates the UUID and returns the ID, letting fixtures keep a **real correlation ID** without knowing entity lifecycles. If a legacy API generates IDs via a DB sequence or ULID, preserve production behavior; fixtures simply receive the public ID without demanding API changes to touch entity `@Id`s.

### Distinguish public APIs from test APIs

**Never add `OrderCommands.createTestOrderWithoutValidation(...)` to production just to make fixtures faster.** If a fixture cannot establish a valid state through a public command, determine what category that state falls into:

- **Valid business state:** Must pass through a real public command/use case.
- **Invalid/abnormal migration state:** Use a test-specific DB seam inside migration/invariant tests instead of muddying public APIs.
- **Simulating external dependencies:** Swap adapters in test configuration rather than mutating domain entities directly.
- **Implementation unit edge cases:** Test inside the `internal` package with explicit ownership.

### How to verify a fixture is cleanly separated

A test in `com.example.shoptest.fixtures` must compile using only `com.example.shop.orders.OrderCommands` / `OrderQueries`, with zero imports of `orders.internal.*`. If you replace the JPA repository with a JDBC adapter while keeping that public API, contract fixtures continue working **without changing test sources**.

## 4. Write reusable fixtures in a test package using public module APIs

**`src/test/java/com/example/shoptest/fixtures/AcceptedOrderFixture.java`**

~~~java
package com.example.shoptest.fixtures;

import java.util.Objects;
import java.util.UUID;
import java.util.function.Supplier;

import com.example.shop.orders.OrderCommands;

public final class AcceptedOrderFixture {

    public record CreatedOrder(
            UUID orderId,
            String customerCode) {}

    private final OrderCommands commands;
    private final Supplier<String> customerCodes;

    public AcceptedOrderFixture(OrderCommands commands) {
        this(commands, () -> "TEST-CUS-" + UUID.randomUUID());
    }

    public AcceptedOrderFixture(
            OrderCommands commands,
            Supplier<String> customerCodes) {
        this.commands = Objects.requireNonNull(commands);
        this.customerCodes = Objects.requireNonNull(customerCodes);
    }

    public CreatedOrder create() {
        return createFor(customerCodes.get());
    }

    public CreatedOrder createFor(String customerCode) {
        if (customerCode == null || customerCode.isBlank()) {
            throw new IllegalArgumentException(
                    "A valid customer code is required");
        }

        UUID id = commands.place(customerCode);

        return new CreatedOrder(
                Objects.requireNonNull(
                        id,
                        "Public order command returned null ID"),
                customerCode);
    }
}
~~~

The fixture imports zero entities, repositories, or consumer implementations. It creates an **accepted order through the real use case** and returns an **immutable handle** containing the order ID and customer code. Using a UUID in the customer code keeps data test-specific and reduces parallel test collisions.

### Why avoid asserting too much inside a fixture?

Never make `create()` wait for invoices, emails, or external workflows by default. Doing so forces every caller of the fixture to boot consumers and await async execution, slowing down suites and blurring scope.

~~~java
// Do not hide waiting for T2 inside the order creation factory:
CreatedOrder create() {
    UUID id = orders.place(...);
    await().until(() -> invoicing.invoiceExists(id)); // Wrong scope.
    return ...;
}
~~~

**Separation of responsibilities:**

- `AcceptedOrderFixture.create`: executes the public producer command and returns a handle.
- Producer module test: verifies `OrderPlaced` was published.
- Consumer integration test: uses `invoicing`'s public API to await post-commit outcomes.
- Data migration test: uses its own SQL fixture if rare schema states must be tested.

### Self-contained fixture unit test without Spring context

**`src/test/java/com/example/shoptest/fixtures/AcceptedOrderFixtureTest.java`**

~~~java
package com.example.shoptest.fixtures;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.*;

import java.util.UUID;

import org.junit.jupiter.api.Test;

import com.example.shop.orders.OrderCommands;

class AcceptedOrderFixtureTest {

    @Test
    void delegates_to_public_order_command() {
        OrderCommands commands = mock(OrderCommands.class);
        UUID id = UUID.randomUUID();

        when(commands.place("CUS-42")).thenReturn(id);

        var fixture = new AcceptedOrderFixture(
                commands, () -> "CUS-42");

        var created = fixture.create();

        assertThat(created.orderId()).isEqualTo(id);
        assertThat(created.customerCode()).isEqualTo("CUS-42");
        verify(commands).place("CUS-42");
        verifyNoMoreInteractions(commands);
    }

    @Test
    void rejects_invalid_fixture_input_before_command() {
        OrderCommands commands = mock(OrderCommands.class);
        var fixture = new AcceptedOrderFixture(
                commands, () -> "  ");

        assertThatThrownBy(fixture::create)
                .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(commands);
    }
}
~~~

**Proven:** The fixture calls the right public command, forwards data per contract, and does not write directly to repositories. **Not proven:** Whether transactions committed or event listeners finished, since mocks test only the helper itself.

### Determinism and lifecycle

| Risk | Avoidance |
| --- | --- |
| Parallel tests share one customer code | Use UUID / unique test-run keys |
| Static fixture holds `List<OrderEntity>` | Never hold mutable global entities |
| Fixed-clock tests collide on timestamps | Pass test-scoped `Clock`/`Supplier` when time logic matters |
| Fixture cleanup deletes all orders | Clean up only test-owned data after async consumers go quiescent |
| Helper spins up Spring context or DB containers | Let test bootstrap own lifecycle; helpers just call APIs |
| Fixture calls `Thread.sleep` to "wait for email" | Consumer tests use Awaitility with public business oracles |
| Test needs an order in an invalid state | Never bypass validation; use dedicated SQL/adapter in migration tests |

**This is a test architecture refactoring, not a demand to make JPA entities public.** Production code keeps its `internal` packages; helpers know only stable contracts.

## 5. Migrate producer module tests to public-contract fixtures

**Before migration**, a test might seed `OrderEntity` straight through `OrderRepository` and assert entity persistence. That exercises neither `OrderCommands.place(...)` nor the `OrderPlaced` event. After migration, tests invoke the **real producer command** and use fixtures solely to trim repetitive setup.

**`src/test/java/com/example/shop/orders/OrderModuleContractTest.java`**

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import com.example.shoptest.fixtures.AcceptedOrderFixture;

@ApplicationModuleTest
class OrderModuleContractTest {

    @Autowired
    OrderCommands commands;

    @Autowired
    OrderQueries queries;

    @Test
    void creates_order_through_public_api_and_publishes_event(
            PublishedEvents events) {

        var fixture = new AcceptedOrderFixture(
                commands, () -> "CUS-" + UUID.randomUUID());

        var created = fixture.create();

        var stored = queries.find(created.orderId())
                .orElseThrow();

        assertThat(stored.customerCode())
                .isEqualTo(created.customerCode());

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId())
                                .isEqualTo(created.orderId()));
    }

    @Test
    void invalid_input_does_not_publish_event(
            PublishedEvents events) {

        var fixture = new AcceptedOrderFixture(commands);

        assertThatThrownBy(() -> fixture.createFor(" "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class))
                .isEmpty();
    }
}
~~~

### Why are two different assertions valuable?

- `queries.find(id)`: Orders are observed through the **public query**, without knowing `OrderEntity` or table names. When `place(...)` runs through a Spring proxy with no outer transaction, this normally reflects committed state.
- `events.ofType(OrderPlaced.class)`: The producer published the right event ID. This is the **event contract**, not proof consumer listeners ran.
- `invalid_input_does_not_publish_event`: Ensures the fixture emits no event for rejected input. Note that because the fixture itself validates blank strings, this test currently proves **fixture fail-fast behavior**, not necessarily producer validation. To verify the *production rule*, also write a test calling `commands.place(" ")` directly so helper validation never hides a production validation bug.

Example test guarding **real validation**:

~~~java
@Test
void production_command_rejects_blank_customer(
        PublishedEvents events) {

    assertThatThrownBy(() -> commands.place(" "))
            .isInstanceOf(IllegalArgumentException.class);

    assertThat(events.ofType(OrderPlaced.class))
            .isEmpty();
}
~~~

### What does `@ApplicationModuleTest` verify?

A Spring Modulith module slice bootstraps `orders` and its required dependencies as configured. **Never** use a producer slice to claim `invoicing` listeners created an invoice draft; those listeners may not even exist in the module test context. If producer tests pass while consumer integration fails, this evidence **narrows the issue** down to event subscription, T2 transaction, DB, or the read path.

In a test carrying an outer `@Transactional` (added by the project), `PublishedEvents` still sees publications **before commit**, whereas `AFTER_COMMIT` listeners have not run yet. Consumer verification in section 6 uses no outer test transaction.

### Do not force contract tests to return internal entities

Anti-pattern:

~~~java
// Anti-pattern in module test using a fixture:
OrderEntity order = fixture.insertedEntity();

assertThat(order.getPersistenceState()).isEqualTo(...);
~~~

Use public `OrderSnapshot`/`OrderQueries` instead. If `OrderEntity`'s mapping itself needs testing, write a module-owned `@DataJpaTest` under `orders.internal` as shown in section 7 rather than stuffing persistence internals into public DTOs.

### Keep test costs low

`AcceptedOrderFixture` is a plain Java helper—it does not spin up Spring contexts or Testcontainers per `create()`. It never waits for emails or invoicing. Only tests needing the producer module bootstrap use `@ApplicationModuleTest`; tests checking only fixture routing use Mockito as in section 4.

## 6. Cross-module integration: fixtures stay implementation-agnostic while outcomes hold

Suppose `invoicing` maintains a **draft read model** from `OrderPlaced`. A draft is not an issued legal invoice; business rules allow eventual consistency. The consumer imports only public `orders.OrderPlaced`.

**`src/main/java/com/example/shop/invoicing/InvoiceState.java`**

~~~java
package com.example.shop.invoicing;

public enum InvoiceState {
    NOT_FOUND,
    DRAFT_READY
}
~~~

**`src/main/java/com/example/shop/invoicing/InvoiceQueries.java`**

~~~java
package com.example.shop.invoicing;

import java.util.UUID;

public interface InvoiceQueries {
    InvoiceState stateOf(UUID orderId);
}
~~~

**`src/main/java/com/example/shop/invoicing/internal/InvoiceDraftWriter.java`**

~~~java
package com.example.shop.invoicing.internal;

import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
class InvoiceDraftWriter {

    private final JdbcTemplate jdbc;

    InvoiceDraftWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void createIfAbsent(UUID orderId) {
        jdbc.update("""
                INSERT INTO invoice_drafts(order_id, state)
                VALUES (?, 'DRAFT_READY')
                ON CONFLICT (order_id) DO NOTHING
                """, orderId);
    }
}
~~~

**`src/main/java/com/example/shop/invoicing/internal/OrderPlacedListener.java`**

~~~java
package com.example.shop.invoicing.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;

@Component
class OrderPlacedListener {

    private final InvoiceDraftWriter writer;

    OrderPlacedListener(InvoiceDraftWriter writer) {
        this.writer = writer;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        writer.createIfAbsent(event.orderId());
    }
}
~~~

**`src/main/java/com/example/shop/invoicing/internal/InvoiceQueryService.java`**

~~~java
package com.example.shop.invoicing.internal;

import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.invoicing.InvoiceQueries;
import com.example.shop.invoicing.InvoiceState;

@Service
class InvoiceQueryService implements InvoiceQueries {

    private final JdbcTemplate jdbc;

    InvoiceQueryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    @Transactional(readOnly = true)
    public InvoiceState stateOf(UUID id) {
        List<InvoiceState> results = jdbc.query(
                """
                SELECT state FROM invoice_drafts
                WHERE order_id = ?
                """,
                (rs, rowNum) -> InvoiceState.valueOf(
                        rs.getString("state")),
                id);

        return results.isEmpty()
                ? InvoiceState.NOT_FOUND
                : results.get(0);
    }
}
~~~

**Illustrative PostgreSQL schema** (add in a version-appropriate project migration; never overwrite legacy migrations):

~~~sql
CREATE TABLE customer_orders (
    id UUID PRIMARY KEY,
    customer_code VARCHAR(120) NOT NULL
);

CREATE TABLE invoice_drafts (
    order_id UUID PRIMARY KEY,
    state VARCHAR(30) NOT NULL
        CHECK (state IN ('DRAFT_READY'))
);
~~~

`ON CONFLICT` requires PostgreSQL or the matching DB-specific upsert syntax. In compatible Spring Modulith versions, `@ApplicationModuleListener` executes asynchronously after producer T1 commits in a new transaction; **returning from the method body does not guarantee T2 has committed**. `InvoiceQueries.stateOf` acts as the public outcome oracle, decoupling tests from internal repositories/entities.

### Integration test blind to both modules' implementations

**`src/test/java/com/example/shop/InvoiceFlowIT.java`**

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import com.example.shop.invoicing.InvoiceQueries;
import com.example.shop.invoicing.InvoiceState;
import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderQueries;
import com.example.shoptest.fixtures.AcceptedOrderFixture;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = "spring.jpa.hibernate.ddl-auto=validate")
class InvoiceFlowIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderCommands commands;
    @Autowired OrderQueries orderQueries;
    @Autowired InvoiceQueries invoiceQueries;

    @Test
    void public_order_command_eventually_creates_draft() {
        var fixture = new AcceptedOrderFixture(commands);
        var created = fixture.create();

        // Producer contract: authoritative order committed.
        assertThat(orderQueries.find(created.orderId()))
                .isPresent();

        // Consumer contract: T2 eventually creates visible draft.
        await()
                .alias("invoice draft for " + created.orderId())
                .atMost(Duration.ofSeconds(8))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(
                                invoiceQueries.stateOf(
                                        created.orderId()))
                                .isEqualTo(InvoiceState.DRAFT_READY));
    }
}
~~~

**Architectural point:** This test imports neither `orders.internal.*` nor `invoicing.internal.*`. If `OrderRepository` is swapped or the consumer switches from JDBC to JPA, the test remains focused on the public **command → event → committed read model** flow.

### Preconditions to state explicitly

- Java 17+, JUnit 5, Spring Boot 3.1+ for `@ServiceConnection`, and compatible Spring Modulith/JPA/JDBC/Awaitility/Testcontainers versions.
- PostgreSQL container requires Docker/container runtime; migrations or test schemas must create the two tables above. `spring.jpa.hibernate.ddl-auto=validate` expects existing schemas and does not create tables.
- `InvoiceFlowIT` is a **two-module** integration test; never rely on a producer's default `@ApplicationModuleTest` to bootstrap the consumer.
- Never put `@Transactional` on the JUnit test method: an outer transaction keeps the producer uncommitted so `AFTER_COMMIT` listeners never run.
- Do not capture query snapshots outside Awaitility; every poll must call `invoiceQueries.stateOf(...)` afresh.
- Align Spring TestContext caching with class-scoped Testcontainers lifecycles: avoid reusing a cached datasource pointing at a stopped container.
- Never call `@AfterEach deleteAll()` while listeners may still be retrying; use unique UUIDs and test-owned fixture lifecycles.
- `InvoiceState.DRAFT_READY` is only a read-model draft and does not promise a finalized legal invoice.

### Comparing old and new seeding approaches

~~~text
OLD:
InvoicingFlowIT
  -> LegacyOrderFixture
  -> OrderRepository.save(OrderEntity)       [private implementation]
  -> test directly calls InvoicingListener   [bypasses event/transaction]

NEW:
InvoiceFlowIT
  -> AcceptedOrderFixture
  -> OrderCommands.place                     [public API + real T1]
  -> publishes OrderPlaced
  -> @ApplicationModuleListener after commit [real event boundary]
  -> InvoiceQueries.stateOf                  [public committed view]
~~~

This shift does not merely make test code "cleaner"—it adds **architectural evidence** that direct seeding previously skipped.

## 7. Do not force every fixture to be black-box: keep internal tests purposeful

Sometimes a scenario genuinely needs an incomplete entity, a legacy row with malformed data, an optimistic locking conflict, or a DB constraint failure. A properly validated public command **refuses to create** such abnormal states. **Never add backdoors to public production APIs** just to make tests easier to write.

### Separate two fixture tiers clearly

**Tier A — Contract fixtures (`com.example.shoptest.fixtures`):**

- Create **business-valid** state via `OrderCommands.place`.
- Know nothing of JPA mappings, repository packages, or SQL table names.
- Used in producer module tests and consumer integration tests.

**Tier B — Implementation fixtures (`orders.internal` in test sources):**

- Support only unit/slice/migration tests belonging to **orders**.
- May instantiate `OrderEntity`, trigger `@Version` conflicts, run native SQL, or intentionally seed invalid legacy rows.
- Must never be imported by `invoicing` or shared helpers in `shoptest.fixtures`.

### Internal mapping unit tests are completely legitimate

**`src/test/java/com/example/shop/orders/internal/OrderEntityMappingTest.java`**

~~~java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest
class OrderEntityMappingTest {

    @Autowired OrderRepository repository;

    @Test
    void maps_customer_code_as_expected() {
        UUID id = UUID.randomUUID();

        repository.saveAndFlush(
                new OrderEntity(id, "CUS-INTERNAL"));

        assertThat(repository.findById(id))
                .isPresent()
                .get()
                .extracting(OrderEntity::customerCode)
                .isEqualTo("CUS-INTERNAL");
    }
}
~~~

Here the test **deliberately verifies persistence mapping**, so importing the repository and entity makes sense. It is not a shared fixture for seeding consumer tests. `@DataJpaTest` may use an embedded database under default auto-configuration; when PostgreSQL constraints or locking are at risk, substitute a production-like Testcontainers database and configure `@AutoConfigureTestDatabase(replace = NONE)` when needed to avoid unintended datasource replacement.

### When a fixture needs to set up state via SQL

For dedicated database migration tests:

~~~java
// src/test/java/com/example/shop/orders/internal/LegacyOrderRowSeed.java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;

final class LegacyOrderRowSeed {

    private final JdbcTemplate jdbc;

    LegacyOrderRowSeed(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    UUID insertLegacyRow(String historicalCode) {
        UUID id = UUID.randomUUID();

        jdbc.update(
                "INSERT INTO customer_orders(id, customer_code)"
                        + " VALUES (?, ?)",
                id,
                historicalCode);

        return id;
    }
}
~~~

**Never reuse `LegacyOrderRowSeed` from `InvoiceFlowIT`.** Its sole reason to exist is testing **orders** SQL schemas/legacy migrations, not simulating an accepted order with a published event. When validation constraints apply, seeding invalid rows may be rejected by the DB; tests must specify the migration phase and schema state.

### Test doubles and time

When an integration test needs a fixed clock, never add test-only setters to `OrderEntity`:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class FixedTimeConfig {

    @Bean
    @Primary
    Clock fixedTime() {
        return Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);
    }
}
~~~

This is a **`@TestConfiguration` skeleton**; include imports for `Clock`, `Instant`, `ZoneOffset`, `Bean`, `Primary`, and `TestConfiguration`, and import the config into the target test context. It only works if production services/adapters **actually inject `Clock`** instead of calling `Instant.now()` directly. For provider failures, use a fake gateway behind a stable port in **test-owned configuration**. Never expose entities or add internal setters solely to fake time.

### Transaction and cleanup ownership

- Internal JPA tests can roll back transactions by default under `@DataJpaTest`.
- Cross-module event tests require **real T1 commits** to trigger `AFTER_COMMIT`; never use an outer rolling-back test transaction as a cleanup shortcut.
- Data in module tests and cross-module ITs must be isolated by `orderId`/schema and cleaned up intentionally.
- Fixtures must never shut down Spring-managed executors, stop containers, or reset static registries in `@AfterEach`.

**Protect both layers properly:** Internal tests verify implementation correctness; contract/integration tests verify **module boundaries and inter-module behavior**, without smuggling implementation dependencies into shared fixtures.

## 8. Migrate legacy fixtures layer by layer rather than mechanically moving packages

A safe refactoring changes **how tests set up state**, not merely changing `package com.example.shop.orders.internal` to `package com.example.shoptest.fixtures`. If the helper still injects `OrderRepository` after moving packages, implementation coupling persists—and teams may even end up making internal classes `public` just to resolve compiler errors.

### Reversible migration sequence

~~~mermaid
flowchart TD
    A["List all usages of LegacyOrderFixture"] --> B["Classify purpose of each test"]
    B --> C{"Does test need a valid business scenario?"}
    C -- "Yes" --> D["Create AcceptedOrderFixture using public OrderCommands"]
    C -- "No, internal mapping/migration" --> E["Keep fixture module-private in test sources"]
    D --> F["Update tests to call public commands + public queries"]
    E --> G["Rename fixture to reflect narrow purpose"]
    F --> H["Producer event + cross-module outcome tests"]
    G --> H
    H --> I["ArchUnit blocks shared fixtures from importing internal"]
    I --> J["Delete unused legacy helpers and bad imports"]
~~~

**Never start by widening visibility from package-private to `public`** on `OrderEntity`, `OrderRepository`, or constructors just to let `shoptest.fixtures` compile.

### Helper conversion map

| Legacy helper | Action | Verification condition |
| --- | --- | --- |
| `LegacyOrderFixture.insertOrder()` calling repository | Replace with `AcceptedOrderFixture.create()` via command | Event published, order readable via public query |
| `LegacyOrderFixture.newOrderEntity()` for JPA unit tests | Keep isolated under `orders.internal` tests | Mapping tests run, never exported to consumers |
| `LegacyOrderFixture.withInvalidStatus()` | Convert to `LegacyOrderRowSeed` for migration/DB tests | No public command backdoors added |
| `LegacyOrderFixture.setClock(...)` | Inject `Clock` via test-only configuration where needed | Production service uses injected clock |
| `LegacyOrderFixture.mockGateway(...)` | Use test-specific fake port/config | Avoid global mocks replacing infrastructure in unrelated ITs |
| `LegacyOrderFixture.deleteAll()` | Drop destructive cleanup, isolate by ID | Never wipe data while listeners are still retrying |
| `LegacyOrderFixture.waitForEverything()` | Move entirely into test outcome assertions | State-setup helpers do not wait for consumers |

### Migrate one test using a strangler approach

**Before:**

~~~java
// Anti-pattern in invoicing test:
var raw = orderFixture.persistEntity("CUS-42");
invoiceListener.on(new OrderPlaced(raw.id()));
assertThat(invoiceRepository.findByOrderId(raw.id()))
        .isPresent();
~~~

Here the test invokes the listener directly and queries the repository, **proving neither Spring event wiring nor post-commit transactions**.

**After:**

~~~java
var accepted = new AcceptedOrderFixture(commands)
        .createFor("CUS-" + UUID.randomUUID());

await()
        .atMost(Duration.ofSeconds(8))
        .untilAsserted(() ->
                assertThat(invoiceQueries.stateOf(
                        accepted.orderId()))
                        .isEqualTo(InvoiceState.DRAFT_READY));
~~~

In the real `InvoiceFlowIT`, commands and queries are `@Autowired` as in section 6. Note that `createFor(...)` is an instance method, so each test method gets a fresh helper or builds one from stable dependencies; never use singleton fixtures with mutable lifecycles.

### Watch for shifting test oracles

Once you remove direct repository seeding, legacy tests may begin **observing more real behavior**:

- Validation in `OrderCommands` may reject arbitrary inputs that old fixtures previously forced in.
- T1 transactions now genuinely commit, surfacing constraints at commit time.
- `OrderPlaced` is now emitted, causing consumers to generate read models.
- Retries and duplicate deliveries require correlation-ID-based cleanup.

If a test turns red after refactoring, do not assume the new fixture is wrong. Classify the cause: **business-invalid state**, **misplaced implementation mapping test**, **event-handling defect**, **test transaction/context misconfiguration**, or **DB infrastructure**. Fix only the layer backed by evidence.

### Sharing fixtures across modules vs. subprojects

Inside a single Spring Boot codebase, `src/test/java/com/example/shoptest/fixtures` works for all tests in the same source set. If `orders` and `invoicing` live in separate Gradle subprojects:

- Use Gradle `java-test-fixtures` or a dedicated **test-scoped** `test-support` artifact when needed.
- Export **public contract fixtures** built on stable DTOs/APIs, not package-private JPA internals.
- Inspect the build dependency graph so `testFixtures` is never pulled into production `implementation`/`runtimeOnly`.
- Never turn test fixtures into a new shared domain module merely because multiple tests reuse a helper.
- Maven test-jar/test-support artifacts likewise require scope discipline; never assume Maven/Gradle enforces module ownership automatically.

Key principle: **fixtures are consumers of public APIs**, not privileged insiders allowed to reach into every production package.

## 9. Verify fixture architecture with ArchUnit alongside `ApplicationModules.verify()`

Calling `ApplicationModules.verify()` alone is not enough to prove test fixtures are decoupled. Spring Modulith's architecture verification primarily inspects **application module structure in production sources**; a fixture in `src/test/java` can keep importing internal packages while production architecture gates pass.

You need **two independent checks**.

### Gate A — Spring Modulith production boundaries

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void checks_production_module_boundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks dependency cycles, accesses outside public module APIs, and declared `allowedDependencies` per module metadata. It **does not** prove test sources lack imports into `orders.internal`.

### Gate B — Shared test fixture package cannot depend on implementation modules

**`src/test/java/com/example/shop/ReusableFixtureArchitectureTest.java`**

~~~java
package com.example.shop;

import static com.tngtech.archunit.lang.syntax
        .ArchRuleDefinition.noClasses;

import org.junit.jupiter.api.Test;

import com.tngtech.archunit.core.importer.ClassFileImporter;

class ReusableFixtureArchitectureTest {

    @Test
    void shared_fixtures_do_not_reference_module_internal_packages() {
        var classes = new ClassFileImporter()
                .importPackages("com.example.shop", "com.example.shoptest");

        noClasses()
                .that()
                .resideInAPackage("com.example.shoptest.fixtures..")
                .should()
                .dependOnClassesThat()
                .resideInAnyPackage(
                        "com.example.shop.orders.internal..",
                        "com.example.shop.invoicing.internal..")
                .check(classes);
    }
}
~~~

ArchUnit is declared in **test dependencies**. Importing `com.example.shop` in the test runtime lets the rule analyze fixture classes alongside production packages; if a runner or build profile omits test classes from the classpath, adjust the import to point at test output directories. This is a **static rule**—it will not catch string-based reflection, direct SQL seeding invalid rows, or fixtures that call public APIs while mocking the event publisher in integration tests.

### Why not forbid all tests from importing `internal`?

An overly broad rule:

~~~text
no test class may import *.internal.*
~~~

would block legitimate tests like `OrderEntityMappingTest`. Hence the rule above targets only the **reusable shared fixture package**. You can extend the gate to keep `invoicing` integration tests from importing `orders.internal`, provided the rule scope distinguishes **module-owned unit tests** from **module-consuming contract tests**.

### Example supplementary rule for a cross-module test package

If the team places all integration tests under `com.example.shop.it`, you can add:

~~~java
noClasses()
        .that()
        .resideInAPackage("com.example.shop.it..")
        .should()
        .dependOnClassesThat()
        .resideInAnyPackage(
                "com.example.shop.orders.internal..",
                "com.example.shop.invoicing.internal..")
        .check(classes);
~~~

Use this snippet only when `com.example.shop.it` **actually exists** and holds contract/integration tests; avoid asserting a test package convention that has not been established.

### Mutations confirming gate effectiveness

| Mutation on a practice branch | Gate that must turn red | Why |
| --- | --- | --- |
| `AcceptedOrderFixture` imports `OrderRepository` | Fixture ArchUnit | Implementation coupling returned |
| Fixture returns `OrderEntity` externally | Fixture ArchUnit | Persistence model leaked |
| Production `invoicing` consumer imports `orders.internal` | `ApplicationModules.verify()` or extra rule | Production module boundary violated |
| Delete `events.publishEvent` from service | Producer `PublishedEvents` | Fixture creates order yet business event is missing |
| Remove `@ApplicationModuleListener` | Cross-module integration | Producer test may stay green |
| Consumer T2 rolls back | Public outcome integration | Listener method return is insufficient |
| `InvoiceFlowIT` reverts to repository seeding | Fixture review / IT ArchUnit rule if applied | Public flow bypassed |
| Duplicate UUIDs or static state across tests | Parallel/isolation tests | Test data leakage |

### Layered CI quality gates

~~~mermaid
flowchart LR
    PR["Pull request"] --> F["Fixture unit tests"]
    F --> M["ApplicationModules.verify()"]
    M --> A["Fixture ArchUnit"]
    A --> PUB["Producer @ApplicationModuleTest"]
    PUB --> S["Module-local JPA slice"]
    S --> IT["Cross-module PostgreSQL IT"]
    IT --> G{"Required evidence passes?"}
    G -- "Yes" --> OK["Merge/release policy"]
    G -- "No" --> FIX["Fix boundary or behavior"]
~~~

**Summary of the two gates:** `ApplicationModules.verify()` checks production APIs/dependencies; ArchUnit verifies shared test helpers **do not sneak in internal dependencies**; integration tests verify modules collaborate properly via public APIs. No gate fully replaces any other.

## 10. Practice tasks, checklist, and refactoring completion criteria

### Evidence-driven practice tasks

**Task A — Classify legacy fixtures.** Given `insertOrderEntity()`, `acceptedOrder()`, `seedInvalidLegacyRow()`, `mockExternalInvoiceService()`, and `waitUntilInvoiced()`, assign each to public contract fixtures, implementation test fixtures, test configuration, or consumer assertions. Explain why dumping them all into `BaseIntegrationTest` fails.

**Task B — Decouple a repository-touching fixture.** Migrate from `LegacyOrderFixture.insertedOrder` calling `OrderRepository` to `AcceptedOrderFixture.create()` calling `OrderCommands.place`. Ensure public record `CreatedOrder` contains no JPA entities.

**Task C — Fixture unit test.** Mock `OrderCommands`, assert the fixture passes the right customerCode, returns the expected ID, and skips the command on invalid input. Do not boot Spring just to unit-test a helper.

**Task D — Producer module contract.** Run `OrderModuleContractTest` with `PublishedEvents`, asserting the event contains the created `orderId`. Temporarily remove `publishEvent`: the test must fail even though `OrderQueries.find` still sees the order.

**Task E — Consumer integration.** On PostgreSQL Testcontainers, create an order via the public fixture and await `InvoiceState.DRAFT_READY` with Awaitility, without importing internal repositories. Temporarily disable the listener: the producer module test may stay green while the consumer test must turn red.

**Task F — Legitimate white-box mapping.** Write `@DataJpaTest` inside `orders.internal` verifying `OrderEntity` mappings and constraints. Do not export that fixture to `com.example.shoptest.fixtures`.

**Task G — Legacy migration state.** Use `LegacyOrderRowSeed` in module-owned migration tests to seed rows disallowed by public commands. Document that the SQL/schema setup is test-only and never use it as the default order builder for consumers.

**Task H — Fake time and external APIs.** Inject `Clock` or a fake gateway via `@TestConfiguration` only in tests requiring them. Verify the production service genuinely uses the injected bean; never add `setNowForTest` setters to JPA entities.

**Task I — Architecture negative controls.** Have `AcceptedOrderFixture` import `orders.internal.OrderEntity`: `ReusableFixtureArchitectureTest` must fail. Restore the API. Add a dependency from a production consumer to `orders.internal`: `ApplicationModules.verify()` must fail under default rules unless an explicit named interface was intentionally exposed and permitted.

**Task J — Cleanup and parallelism.** Run integration tests in parallel with distinct UUIDs. Never let one test truncate tables while another test's callbacks may still be retrying. Document T1/T2 transactions and completion conditions before cleanup.

### Self-assessment questions

1. Why does moving a fixture file to `shoptest.fixtures` while still importing `orders.internal` fail to truly separate dependencies?
2. When is a fixture allowed to access internal JPA entities or repositories?
3. Why can seeding consumer tests via a repository miss `OrderPlaced` bugs?
4. Why should you never make `OrderEntity` `public` just so a fixture compiles?
5. Should `AcceptedOrderFixture` await async consumers? Why or why not?
6. What does `PublishedEvents` prove, and what does it leave unproven?
7. Which public oracle does a cross-module test need to confirm consumer T2 committed?
8. Why can `@Transactional` on a JUnit integration test cause false timeouts?
9. When should you use `@DataJpaTest` instead of `@ApplicationModuleTest`?
10. Why does keeping a dedicated SQL migration helper not conflict with public contract fixtures?
11. Does Spring Modulith's `ApplicationModules.verify()` automatically police test-source imports?
12. Which ArchUnit rule targets only **shared fixtures** without banning internal unit tests?
13. Why must fixtures never shut down Spring executors or Testcontainers themselves?
14. What breaks if a `testFixtures` artifact leaks into production runtime?
15. If a fixture changes and public tests fail, should you investigate producer validation/events, consumer wiring, or the fixture first?

### Pre-approval PR checklist

- [ ] Cataloged legacy fixtures and their rightful owners.
- [ ] Distinguished **valid business scenario** fixtures from **white-box implementation** fixtures.
- [ ] Shared fixtures live in `src/test/java` or test-support scope, never production runtime.
- [ ] Shared fixtures do not import `orders.internal`/`invoicing.internal` or internal entities/repositories.
- [ ] Fixtures call public `OrderCommands` and return immutable `CreatedOrder`/business IDs.
- [ ] Fixtures do not force constructors/entities `public` or add test-only business backdoors.
- [ ] Fixtures do not instantiate Spring contexts, DataSources, or Testcontainers themselves.
- [ ] Fixtures do not hide Awaitility/`Thread.sleep` waits for out-of-scope consumers.
- [ ] Customer/test identifiers are unique per test; zero shared static mutable state.
- [ ] Invalid/migration data tests use narrowly scoped internal seams without leaking to consumers.
- [ ] Producer `@ApplicationModuleTest` + `PublishedEvents` verify event ID and payload.
- [ ] Producer validation is tested **directly**, not masked by fixture-level checks alone.
- [ ] Cross-module integration executes real Spring event wiring and real T1/T2 commits.
- [ ] Consumer outcomes are read through public `InvoiceQueries`, never private repositories.
- [ ] PostgreSQL/Testcontainers used when isolation, upserts, or constraints are part of the claim.
- [ ] No accidental outer test transactions blocking `AFTER_COMMIT`.
- [ ] Fresh Awaitility queries used rather than cached snapshots or fixed sleeps.
- [ ] Test-owned fixture cleanup avoids touching data while async workers remain active.
- [ ] Test clocks/fake gateways injected in explicit test contexts without leaking across suites.
- [ ] `ApplicationModules.verify()` continues guarding production module boundaries.
- [ ] ArchUnit checks shared fixture packages depend on zero implementation internals.
- [ ] Legitimate white-box tests inside `orders.internal` remain permitted.
- [ ] CI enforces unit fixture, producer module, JPA slice, and cross-module integration tests.
- [ ] Mutation checks verify each gate catches its intended failure class.
- [ ] Changing repositories/JPA adapters requires zero changes to contract fixtures.
- [ ] Migration summary shows genuine coupling reduction, not merely package renames.

**Key takeaway:** "Separating test fixtures from implementation packages" means switching **test dependencies** from implementation details to **public module contracts**, not just moving files into a new directory. Shared fixtures create valid business state solely via `OrderCommands` and return business handles; internal unit/slice tests retain ownership of entities/repositories where claims genuinely require them. Combine `@ApplicationModuleTest` + `PublishedEvents`, integration outcomes via `InvoiceQueries`, `ApplicationModules.verify()`, and ArchUnit so refactoring a legacy app **cuts coupling without losing event, transaction, or boundary evidence**.


