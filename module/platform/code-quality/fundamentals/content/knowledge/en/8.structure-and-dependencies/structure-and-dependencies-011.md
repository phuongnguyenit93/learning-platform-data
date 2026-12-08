# Distinguishing File Organization from Real Architectural Boundaries

A Java project may have `controller/`, `service/`, `repository/`, and `domain/` folders neatly arranged, yet when switching databases, both API controllers and pricing rules have to change. Conversely, a small application with only a few packages can remain easy to maintain if components hold clear responsibilities, communicate through stable contracts, and do not reach into each other's internal details.

In the **Structure and Dependencies** chapter of **CODE_QUALITY_FUNDAMENTALS**, two things must be distinguished: **file organization** helps developers locate code; **architectural boundaries** govern which component is allowed to know, use, and change another component. Being able to tell them apart helps assess whether code is reliable, understandable, and easy to change when business requirements or technology evolve.

## 1. Directory Structure Is a Map; Boundaries Are Rules of Relationship

Suppose source code is arranged as:

```text
src/main/java/com/example/orders/
├── controller/
│   └── OrderController.java
├── service/
│   └── OrderService.java
├── repository/
│   └── JdbcOrderRepository.java
└── model/
    └── Order.java
```

This layout only states **which file sits where**. It does not answer:

- Can `OrderService` instantiate `JdbcOrderRepository` directly?
- Is `OrderController` allowed to run SQL or compute discounts itself?
- Does `Order` depend on HTTP, JDBC, or frameworks?
- When migrating JDBC to another data store, which components need editing?
- Which component owns the rule "discount must not exceed order subtotal"?

To answer, examine **dependency relationships, contracts, and responsibility ownership**.

| Perspective | File / Package Organization | Architectural Boundary |
| --- | --- | --- |
| Primary purpose | Place code where it is easy to find | Control dependencies and the blast radius of changes |
| Visible cues | Folders, file names, package names | Import direction, calls, public contracts, data, and responsibilities |
| How to inspect | Browse directory tree | Trace callers, data types, data flow, and change propagation |
| Enforcement power | Does not by itself prevent cross-layer calls | Can use visibility limits, modules, architecture tests, and review |
| Symptom of trouble | Files hard to locate; folder names fail to reflect function | A local change forces edits across unrelated places |

**A package named `domain` does not automatically create a "domain layer."** If classes inside that package call REST clients directly, return `ResponseEntity`, or know SQL table layouts, business rules depend on technical details regardless of file location.

## 2. Real Dependencies Worth Observing

When saying "A depends on B," ask **in what sense**. The following kinds can overlap:

| Dependency Kind | Example | Impact on Modifiability |
| --- | --- | --- |
| **Source / compile-time** | `CreateOrder` imports `JdbcOrderRepository` | Changing JDBC types, APIs, or libraries can force business classes to edit/recompile |
| **Runtime invocation** | `CreateOrder` calls `save` on a repository instance | Requires clear contracts on success, failure, latency, and side effects |
| **Data** | Multiple components read/write the same `orders` table | Schema or state-rule changes can ripple everywhere without imports |
| **Ordering / temporal** | Inventory reservation must finish before charging | Reordering steps can break invariants or introduce new failure states |
| **Deployment / operational** | Two services only work when upgraded together | Splitting into two repos has not achieved independent deployability |
| **Knowledge of internal details** | A class inspects vendor-specific payment error codes | Swapping providers drags business logic into edits |

**Compile-time dependencies** and **runtime call paths** do not have to point the same way. A business service can invoke `OrderRepository.save(...)` through an interface; at runtime, execution enters a JDBC object, while business source code **never imports the JDBC class**. That is the core of structuring boundaries via **dependency inversion**.

On the other hand, an application can have zero direct imports between components yet remain tightly coupled via table names, event schemas, global data, or API call ordering. Therefore, scanning imports alone is **necessary but insufficient** to understand architecture.

## 3. A Tidy Folder Layout Whose Boundaries Still Leak

Consider an order-creation system. Illustrative policy: subtotal is non-negative, discount is non-negative and never exceeds subtotal; amount due equals subtotal minus discount.

Code like the following might live in the `service/` folder:

```java
package com.example.orders.service;

import com.example.orders.repository.JdbcOrderRepository;

public final class CreateOrderService {
    private final JdbcOrderRepository jdbcOrders;

    public CreateOrderService(JdbcOrderRepository jdbcOrders) {
        this.jdbcOrders = jdbcOrders;
    }

    public long create(long id, long subtotalVnd, long discountVnd) {
        if (subtotalVnd < 0 || discountVnd < 0
                || discountVnd > subtotalVnd) {
            throw new IllegalArgumentException("invalid amounts");
        }
        long amountDueVnd = subtotalVnd - discountVnd;
        jdbcOrders.insertOrder(id, amountDueVnd);
        return amountDueVnd;
    }
}
```

This is an **illustrative snippet**: assume `JdbcOrderRepository` has method `insertOrder(long, long)`. Even without the full project, the issue is clear: `CreateOrderService` **calls and knows a concrete storage class**. Moving the repository file to another package does not remove that dependency.

Practical consequences:

1. Testing order creation typically requires preparing a concrete JDBC class or resorting to awkward workarounds.
2. Changing storage mechanisms risks editing field declarations, constructors, and calls inside the business class.
3. If `JdbcOrderRepository` leaks `SQLException` or table row types, storage details spill into business logic.
4. The team may believe they have a "three-layer architecture" just because three folders exist, while substitutability of technical details remains weak.

This **does not mean** no class may depend on JDBC. A persistence adapter exists specifically to work with JDBC. The issue is that **the component responsible for enforcing business rules** is forced to know a concrete storage choice.

## 4. Meaningful Boundaries: Core Owns Contracts, Outer Layers Implement Details

Another way to structure this places **business models and rules** at the core; **use cases** know storage interfaces; **JDBC adapters** implement those interfaces; and application startup wires components together.

```mermaid
flowchart LR
    WEB["Web / API adapter"] --> APP["Application / use case"]
    APP --> DOMAIN["Domain / order rules"]
    INFRA["Infrastructure / JDBC adapter"] --> APP
    INFRA --> DOMAIN
    BOOT["Composition root"] --> WEB
    BOOT --> APP
    BOOT --> INFRA
```

**Arrows in this diagram represent source-code dependency direction**: web controllers and storage adapters both know application contracts; the core knows no concrete JDBC class. **Runtime execution flow** still travels from web into application, then through the application interface to the JDBC adapter:

```mermaid
sequenceDiagram
    participant Client
    participant Web as API adapter
    participant UseCase as CreateOrder
    participant Port as OrderRepository (interface)
    participant Adapter as JdbcOrderRepository
    participant DB as Database
    Client->>Web: Create order request
    Web->>UseCase: execute(...)
    UseCase->>UseCase: new Order(...) and validate invariants
    UseCase->>Port: save(order)
    Note over Port,Adapter: At runtime, the implementing instance is the JDBC adapter
    Port->>Adapter: save(order)
    Adapter->>DB: INSERT
    DB-->>Adapter: Result
    Adapter-->>UseCase: Done
    UseCase-->>Web: Order
    Web-->>Client: Response
```

Both diagrams are right from two different viewpoints. Never treat **call order** as a reason for every class to depend directly on the concrete implementation of the next step.

### 4.1. Enforcing Rules Inside the Domain Model

With **Java 17**, an order can be modeled as a `record`. File `domain/Order.java`:

```java
package com.example.orders.domain;

public record Order(
        long id,
        long merchandiseSubtotalVnd,
        long discountAmountVnd) {

    public Order {
        if (id <= 0 || merchandiseSubtotalVnd < 0
                || discountAmountVnd < 0
                || discountAmountVnd > merchandiseSubtotalVnd) {
            throw new IllegalArgumentException("invalid order amounts or id");
        }
    }

    public long amountDueVnd() {
        return merchandiseSubtotalVnd - discountAmountVnd;
    }
}
```

This boundary guards invariants: subtotal and discount are valid, and amount due is non-negative. With validated non-negative inputs, `long` subtraction cannot overflow. The model imports no HTTP, JDBC, or database config.

In a real system, order models hold many more rules. Here we intentionally keep rules minimal to highlight **dependency relationships**, rather than presenting this example as a complete e-commerce design.

### 4.2. Use Case Depends on a Contract Controlled by the Application

File `application/OrderRepository.java`:

```java
package com.example.orders.application;

import com.example.orders.domain.Order;

public interface OrderRepository {
    void save(Order order);
}
```

File `application/CreateOrder.java`:

```java
package com.example.orders.application;

import com.example.orders.domain.Order;
import java.util.Objects;

public final class CreateOrder {
    private final OrderRepository orders;

    public CreateOrder(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    public Order execute(
            long id, long merchandiseSubtotalVnd, long discountAmountVnd) {

        Order order = new Order(
                id, merchandiseSubtotalVnd, discountAmountVnd);
        orders.save(order);
        return order;
    }
}
```

`CreateOrder` knows **the required behavior** is "persist a valid order"; it does not know which SQL statement persists it. When creating an invalid `Order`, the constructor throws before the repository is ever called. That follows directly from how contracts and invariants are placed.

The `OrderRepository` interface **belongs to the side needing the capability**, not necessarily alongside the adapter. Placing the contract in application allows a new storage detail to implement it without pulling JDBC code into the core.

### 4.3. Outer Adapter Implements Persistence

File `infrastructure/JdbcOrderRepository.java`:

```java
package com.example.orders.infrastructure;

import com.example.orders.application.OrderRepository;
import com.example.orders.domain.Order;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    @Override
    public void save(Order order) {
        String sql =
                "INSERT INTO orders (id, amount_due_vnd) VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, order.id());
            statement.setLong(2, order.amountDueVnd());
            statement.executeUpdate();
        } catch (SQLException error) {
            throw new IllegalStateException("cannot persist order", error);
        }
    }
}
```

The example assumes an `orders` table with `id` and `amount_due_vnd` columns, and a configured `DataSource`. The adapter is the right place for SQL, connections, and driver operations. In production code, also define **error contracts** (e.g., duplicate order IDs, lost connections, timeouts), transactions, and storing enough data to reconstruct orders. Using `IllegalStateException` here only illustrates shielding `SQLException` from the use case, not a complete error-handling strategy.

### 4.4. Wiring Component May Know Both Sides

File `bootstrap/OrderWiring.java`:

```java
package com.example.orders.bootstrap;

import com.example.orders.application.CreateOrder;
import com.example.orders.infrastructure.JdbcOrderRepository;
import javax.sql.DataSource;

public final class OrderWiring {
    private OrderWiring() {}

    public static CreateOrder createUseCase(DataSource dataSource) {
        return new CreateOrder(new JdbcOrderRepository(dataSource));
    }
}
```

`OrderWiring` is the **composition root**: where production objects are assembled. It is allowed to depend on JDBC details and use cases because its job is precisely **choosing concrete wiring**. What must be avoided is letting JDBC details slip into `CreateOrder` or `Order`.

With a dependency injection framework, wiring may live in config classes or container definitions. **Using DI annotations does not automatically guarantee good architecture**; verify whether injected types are contracts or concrete details, and check real source-code dependency direction.

### 4.5. Verify by Substitutability, Not Folder Names

The core of this example can be tested with a fake repository without setting up a database:

```java
package com.example.orders.application;

import com.example.orders.domain.Order;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CreateOrderTest {
    @Test
    void createsValidOrderWithoutJdbc() {
        AtomicReference<Order> saved = new AtomicReference<>();
        CreateOrder useCase = new CreateOrder(saved::set);

        Order created = useCase.execute(12L, 500_000L, 50_000L);

        assertEquals(450_000L, created.amountDueVnd());
        assertSame(created, saved.get());
    }

    @Test
    void invalidDiscountDoesNotReachRepository() {
        AtomicReference<Order> saved = new AtomicReference<>();
        CreateOrder useCase = new CreateOrder(saved::set);

        assertThrows(IllegalArgumentException.class,
                () -> useCase.execute(12L, 100_000L, 120_000L));

        assertNull(saved.get());
    }
}
```

This demonstrates that **the core executes with an alternative implementation of the persistence contract** while `CreateOrder` stays untouched. These tests do not prove the JDBC adapter works against a real schema: that still needs integration tests against a matching database. Both layers get separate tests because **each boundary carries different risks**.

## 5. Signs That a Real Boundary Exists

A useful boundary is not just drawn on a diagram—it can be observed when writing code and changing the system.

| Signal | Verification Question | Sign of a Clear Boundary |
| --- | --- | --- |
| **Dependency direction** | Does the business core import specific HTTP/JDBC/framework types? | Business rules know nothing of adapter details |
| **Contract** | Which behavior does the consumer need, and how are inputs/outputs and errors defined? | Contract serves the use case; details stay on the implementation side |
| **Ownership** | Which component may mutate order invariants? | One clear place guards rule consistency |
| **Substitutability** | Does swapping JDBC for another adapter edit order rules? | Core stays intact; wiring and adapter change |
| **Test independence** | Does testing pricing require network or database? | Pure rules test cleanly without infrastructure |
| **Change propagation** | Does changing API format force editing pricing or schema? | Boundary mapping absorbs format changes when business meaning holds |
| **Data limits** | Do external parts directly write tables or mutate state owned by another module? | All updates go through proper interfaces and ownership rules |

Never enforce "every change must touch only one file." Some business requests **genuinely must** touch multiple components, such as adding a new payment step. What we want to minimize is **unnecessary propagation caused by misplaced dependencies**, not all multi-file changes.

## 6. Things That Look Like Boundaries Yet May Not Be

### 6.1. Separate Packages That Still Cross-Implement Rules

For example, `com.example.orders.api` computes discounts itself while `com.example.orders.application` computes discounts again. Despite separate packages, **two owners of the same rule** now exist and will easily drift when thresholds change. Decide where decisions happen and which layer only transforms data.

### 6.2. Using Interfaces That Still Expose Technology Details

An interface named `OrderRepository` that returns `ResultSet` and throws `SQLException` drags JDBC concepts into its callers:

```java
// Example of a leaky contract, NOT a recommended design:
interface OrderRepository {
    java.sql.ResultSet findRows(String sql) throws java.sql.SQLException;
}
```

Renaming a class to "port" is not enough. Contracts should express meaningful behavior such as `save(Order order)`, `findById(OrderId id)`, and domain-appropriate error representations. **Not every layer needs an interface**: if an internal detail is stable, needs no substitution, and an interface merely mirrors the single class's signatures, it adds concepts to track without shielding any real change.

### 6.3. Splitting Services Yet Mutating Shared Tables Directly

Two microservices `orders` and `billing` may live in separate repositories and run in separate processes while still writing directly to the same `orders.payment_status` table. When schema or status rules change, they must deploy in lockstep. **Deployment boundaries** exist, yet **data-ownership and change boundaries** remain weak.

A common alternative is each service owning its own data and publishing needed API/event contracts. However, that choice introduces latency, eventual consistency, retries, and reconciliation. Do not split into microservices just to make a folder tree look "architecturally pure."

### 6.4. A `shared` Folder Becomes a Bypass

Putting business entities, status enums, and fee helpers into `shared` for every module to import can create unintended coupling. When one module needs an isolated change, every consumer of `shared` is affected. Share only things that genuinely share **semantics, lifecycle, and ownership**; data exchanged between modules may need boundary translation objects instead of sharing internal models.

### 6.5. Splitting Small Classes Yet Forming Dependency Cycles

Classes `OrderService → PaymentService → OrderService` still form a dependency cycle even if files reside in different packages. Cycles obscure initialization order, orchestration ownership, and edit impact. To fix them, locate the **misplaced contract or responsibility**, such as moving orchestration into a clear use case or using events where business needs fit.

## 7. Data, Transaction, and Error Boundaries Matter Too

Code layout is only one perspective. For state-mutating operations, also ask:

- **Who owns invariants?** E.g., "subtotal is non-negative," "a paid order cannot be charged twice."
- **When are invariants guaranteed?** After every public method, within a database transaction, or after cross-system reconciliation?
- **How do errors cross boundaries?** Technical exceptions, business rejection outcomes, or indeterminate states?
- **Which component decides retries?** If a call succeeded on the partner side yet the response was lost, retrying without idempotency can execute twice.

`OrderRepository.save(...)` above hides SQL from the use case, yet does not by itself decide **whether creating an order and deducting inventory share one transaction**. If two actions live in different services, a repository interface alone cannot guarantee flow atomicity. You need an explicitly designed transaction, state, and recovery model.

Good architectural boundaries let you answer: **who is responsible for handling failure**, and **which contracts still hold when failure happens**. Drawing a "payment service" box and arrows is not enough.

## 8. How to Check Boundaries in a Java Project

A practical evaluation workflow consists of:

1. **Pick a concrete change**, such as switching order storage from JDBC to another adapter or changing discount rules. Avoid judging architecture solely from diagrams.
2. **Locate rule ownership:** where is "discount does not exceed subtotal" enforced? How many copies exist?
3. **Map the dependency graph:** record which component imports which types, calls which APIs, and accesses which data. Distinguish import direction from runtime request flow.
4. **Inspect contracts at boundaries:** are inputs/outputs, errors, and domain units independent of concrete libraries?
5. **Trace change impact:** if swapping adapters, which files actually need edits? If updating policy, are data-mapping layers affected?
6. **Verify behavior and boundaries:** run unit tests on rules, integration tests on adapters, and relevant cross-component flows.

To avoid relying on intuition alone, record evidence:

| Hypothesis | Observation Before Change | Expected Evidence After Improvement |
| --- | --- | --- |
| Pricing logic depends on JDBC | Use case imports `JdbcOrderRepository` | Zero JDBC imports in application/domain; pricing remains testable |
| API and business logic are mixed | Controller decides discounts itself | Controller maps data; use case/domain hold rules |
| Multiple places mutate order state | API and background job update table directly | Documented and tested update-ownership contract exists |
| Changing one rule causes wide edits | Editing price threshold updates multiple copies | Rule has one clear owner; paths share semantics |

These are **observational criteria** for a proposed change, not completed measurements. Before claiming improvement, measure and verify in the real project; number of edited files is not the sole measure of maintainability.

### 8.1. Tools That Help Guard Dependency Direction

In Java, teams can combine:

- **Access modifiers:** choose `private`, package-private, or `public` thoughtfully; avoid exposing internal types unnecessarily.
- **Module/build boundaries:** Java modules (JPMS), Gradle/Maven modules, or other build structures restrict classpaths and dependency direction.
- **Architecture checks:** tools like ArchUnit verify package rules, dependency constraints, and detect certain cycles.
- **Code review and integration tests:** cover relationships static source analyzers miss, such as SQL accessing tables outside ownership or event compatibility.

Example checking **direct class dependencies** with ArchUnit (assuming the project configured the library):

```java
package com.example.orders.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example.orders")
class BoundaryRulesTest {
    @ArchTest
    static final ArchRule applicationDoesNotKnowInfrastructure =
            noClasses()
                .that().resideInAPackage("..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage("..infrastructure..", "..web..");

    @ArchTest
    static final ArchRule domainDoesNotKnowAdapters =
            noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAnyPackage("..application..",
                                    "..infrastructure..",
                                    "..web..");
}
```

These two rules warn when someone accidentally adds an import or type reference violating the chosen dependency direction. They **do not prove** data boundaries, transactions, runtime reflection, or independent deployability are sound. Pair them with specifications, real architectural context, and behavioral tests.

### 8.2. When Extra Layers or Interfaces Are Unnecessary

If a small CLI tool simply sums values from a CSV file with few details likely to swap, a couple of clearly responsible classes suffice. Creating `CsvPort`, `CsvAdapter`, `CsvFactory`, and `CsvCoordinator` without real variants or reasons to change adds reading overhead.

Ask **"which change or invariant does this boundary protect?"** If you cannot answer with a concrete scenario, keep structure simple and introduce boundaries when real needs emerge.

## 9. Applied Exercise

**Scenario:** a course management system has `controller`, `service`, `repository`, and `model` folders. Observed facts:

- `EnrollmentController` queries the `enrollment` table directly to check remaining seats.
- `EnrollmentService` instantiates `MySqlEnrollmentRepository` itself and uses `ResultSet` types.
- A background job also updates seat counts with its own SQL.
- When changing "maximum 30 students per course" to "per-section limit," the team had to edit controller, service, and job.
- All enrollment-creation tests require running MySQL.

Complete the following:

1. **Identify three breached boundaries.** For each, state which dependency or rule sits under the wrong responsibility.
2. **Sketch the desired dependency direction.** Distinguish controller, enrollment use case, invariant-holding model, persistence contract, and MySQL adapter.
3. **Propose a contract.** Which operations does business logic need to check and reserve a seat? How should full courses, duplicate enrollments, and database errors be represented?
4. **Evaluate concurrency.** If two students enroll for the last seat simultaneously, is checking `remaining > 0` in Java sufficient? Which database transaction/synchronization mechanism is needed?
5. **Propose verification evidence.** Name unit tests that can run without MySQL, integration tests that still need MySQL, and rules checkable automatically.

**Self-check guide:** Neat folders do not protect boundaries if controllers and jobs manipulate business tables directly. A sound design keeps enrollment rules and "course full" reporting clearly owned; the use case depends on an appropriate contract, and the MySQL adapter executes persistence. However, **reserving the last seat is a concurrent-update problem**, so check-then-write as two separate operations can over-enroll. Use conditional updates or transactions with proper locking, and test under contention. Adding an interface alone does not solve that.

## 10. Key Takeaways

- **Folders and packages aid navigation**, yet do not automatically restrict imports, data access, or rule edits.
- **Architectural boundaries are defined by real relationships**: dependency direction, contracts, responsibilities, data, and error handling.
- **The business core should stay independent of volatile details when that adds value**; adapters and the composition root handle technology integration.
- **Interfaces help only when guarding a meaningful contract**; naming something "port," "service," or "repository" does not substitute for dependency analysis.
- **Evaluate via change impact and testing**: swap adapters, guard invariants, test error paths, and verify which places actually change.

Change-friendly architecture is not built merely by moving files around. It emerges when a team **clearly defines who owns business decisions, who is allowed to depend on whom, and what is guaranteed across every boundary**.
