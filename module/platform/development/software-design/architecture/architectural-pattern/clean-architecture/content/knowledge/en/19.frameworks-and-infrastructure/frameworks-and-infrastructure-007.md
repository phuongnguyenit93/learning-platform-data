# Choosing the Right Level of Isolation When Using Spring Boot, JPA, or Similar Frameworks

**Clean Architecture does not require eliminating Spring Boot or JPA.** It requires placing **business policy** where those technologies do not unduly dictate it. Spring Boot can continue providing HTTP routing, security, dependency injection, transactions, observability, and lifecycle; JPA can provide object-relational mapping and persistence. The architectural question is not "whether to use a framework," but **how much of the inner code may know about the framework, and how much business policy changes if technology changes?**

Consider a course-registration system using `@RestController`, `@Service`, `JpaRepository`, and `@Entity`. In a small internal CRUD app, a service calling a Spring Data repository directly can be acceptable. Yet as eligibility, reservation, and enrollment-confirmation rules grow complex, an `EnrollmentService` calling `EntityManager` directly, throwing `DataIntegrityViolationException` into the controller, and relying on lazy loading to make policy decisions couples the core to the framework. When migrating REST to a message consumer, replacing the ORM, or testing use cases without booting a Spring context, that coupling becomes a real cost.

This lesson belongs to the **Frameworks and Infrastructure** chapter of the Clean Architecture module. The goal is to choose an **intentional level of isolation** between domain/application and Spring Boot, JPA, or similar technologies; and to design entities, use cases, boundaries, adapters, composition roots, and dependency-direction tests under the **Dependency Rule**. This lesson does not treat "maximum separation" as an end in itself. Instead, learners weigh domain complexity, rate of change, mapping cost, and transaction guarantees to choose a solution **strong enough to protect policy without creating ceremonial architecture**.

## 1. What kind of "isolation" are we talking about here?

Two forms of "isolation" are easily confused when working with JPA:

- **Architectural isolation**: the degree to which entities/use cases **do not depend** on Spring/JPA APIs, annotations, lifecycles, and data models. This is the **primary topic** of this lesson.
- **Transaction isolation level**: `READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE`, or equivalent; governs which concurrent read/write schedules are permitted in the database. It affects consistency and **does not automatically make an application framework-independent**.

An application can run `SERIALIZABLE` transactions yet violate the Dependency Rule because its domain imports `EntityManager`. Conversely, an application can have a pure-Java domain while using `READ_COMMITTED` with appropriate locking/conditional updates to preserve invariants.

### Forms of dependency to recognize

| Dependency form | Example | Architectural question |
| --- | --- | --- |
| **Compile-time imports** | `application` imports `org.springframework...`, `jakarta.persistence...` | If we remove the framework, must the use case change? |
| **Data shapes** | Use case accepts `OrderJpaEntity` or `Pageable` | Is the domain language dictated by ORM/web APIs? |
| **Lifecycle and proxies** | Relying on open sessions, lazy associations, transactional proxies | Can the use case run directly in a unit test and still behave right? |
| **Infrastructure errors** | `DataAccessException` leaks through a port | Is policy forced to understand SQL drivers/constraints? |
| **Transaction boundaries** | `@Transactional` on services, propagation, flushing | Where are side effects requiring atomicity coordinated? |
| **Wiring/runtime** | `@Configuration`, DI container, application startup | Who selects implementations; does inner code instantiate adapters? |
| **Build system** | Domain module depends on a Spring starter | Is the Dependency Rule enforced or just drawn on slides? |

A "small" dependency can still be a reasonable decision. For instance, `@Transactional` on an application service speeds up delivery while creating a dependency on **Spring transaction interception**. The team should understand the trade-off instead of declaring every annotation wrong or every annotation harmless.

## 2. The Dependency Rule is the standard, not folder count

```mermaid
flowchart LR
    Client["REST / Batch / CLI"] --> InAdapter["Spring Controller / input adapter"]
    InAdapter --> InPort["ChangeDeliveryAddress input boundary"]
    Handler["ChangeDeliveryAddress use case"] --> InPort
    Handler --> Domain["Order / DeliveryAddress"]
    Handler --> OutPort["OrderStore output port"]
    JpaAdapter["JpaOrderStore adapter"] --> OutPort
    JpaAdapter --> Domain
    JpaAdapter --> Jpa["Spring Data JPA / EntityManager"]
    Jpa --> Db[("Database")]
    Root["Spring Boot composition root"] --> InAdapter
    Root --> Handler
    Root --> JpaAdapter
```

The diagram shows **responsibility relationships and dependency direction**. The use case calls the output port at runtime; the adapter implements that port, so in source code **the adapter depends on an interface owned by the inside**, with no inward-to-outward imports.

Under relatively strict isolation:

```text
domain/
  Order.java
  DeliveryAddress.java
  OrderStatus.java
    No imports of org.springframework.*, jakarta.persistence.*

application/
  ChangeDeliveryAddress.java
  ChangeDeliveryAddressHandler.java
  OrderStore.java
  ChangeAddressCommand.java
  ChangeAddressResult.java
    Depends on domain; does not depend on web/JPA.

adapters/in/http/
  ChangeAddressController.java
    Depends on input boundary, Spring MVC/Security.

adapters/out/jpa/
  OrderRecord.java
  SpringOrderJpaRepository.java
  JpaOrderStore.java
  OrderRecordMapper.java
    Depends on application port + domain + JPA.

bootstrap/
  Application.java
  UseCaseConfiguration.java
    Configures Spring and selects implementations.
```

**Folder names alone do not guarantee dependency direction.** If `application/ChangeDeliveryAddressHandler.java` imports `JpaOrderStore`, then despite tidy folders, policy still depends on the adapter. Conversely, a single-module Java project with strict package rules and architecture tests can maintain solid isolation even before splitting Maven/Gradle modules.

### Which boundaries are being protected?

- **Domain**: invariants, value objects, entities, state transition rules.
- **Application**: actor goals, use case orchestration, input/output ports, and business outcomes.
- **Interface adapters**: translating HTTP/JSON/principals and results into protocols; converting DB rows/ORM entities into domain models.
- **Frameworks/infrastructure**: Spring Boot, Spring Data JPA, database drivers, Spring Security, message brokers, configuration.
- **Composition root**: instantiating objects, selecting implementations, configuring transactions/exception mapping.

In Spring Boot, interface adapters and infrastructure usually run inside the same Spring application; that **does not mean** Spring APIs belong down in the domain.

## 3. Four levels of isolation you can choose

There is no universal standard mandating these names. This is a **pragmatic evaluation scale** for teams to choose from.

### Level 0 — Framework-centric, controller/service calls persistence directly

```java
// Fast example but high coupling: controller knows JPA repository
@RestController
class OrdersController {
    private final SpringDataOrderRepository orders;

    OrdersController(SpringDataOrderRepository orders) {
        this.orders = orders;
    }

    @PatchMapping("/orders/{id}/address")
    void changeAddress(@PathVariable UUID id, @RequestBody Map<String, String> body) {
        var entity = orders.findById(id).orElseThrow();
        entity.setAddressLine1(body.get("line1"));
        orders.save(entity);
    }
}
```

Pros: fewer classes, very fast for CRUD or demos. Cons: validation, authorization, transactions, and rules for "when an address may change" easily scatter into controllers; HTTP, JPA, and policy mix together.

**Suitable only** for small prototypes, low-policy operations, or short-lived code where rewrite costs are explicitly accepted. With critical side effects, multi-user concurrency, or multiple channels, this foundation quickly becomes hard to keep correct.

### Level 1 — Spring service as application layer, using JPA pragmatically

```java
@Service
public class ChangeAddressService {
    private final SpringDataOrderRepository orders;

    public ChangeAddressService(SpringDataOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void change(UUID id, AddressInput input) {
        var order = orders.findById(id).orElseThrow();
        order.changeAddress(input);
        // ORM dirty checking persists state on transaction flush/commit.
    }
}
```

This is a common choice: thin controllers, logic centered in services, `@Transactional` on a clear boundary, JPA managing object state. **Do not automatically dismiss it as wrong.** If the domain is simple, the ORM rarely changes, the team knows Spring well, and mapping costs aren't justified, it can be a sweet spot.

However, the application service imports Spring and Spring Data APIs; `order` is likely a JPA-managed entity. Pure unit tests on logic may run, yet behaviors relying on transaction proxies, lazy loading, flush timing, and dirty checking require Spring/JPA tests. As the domain grows more complex, watch whether sharing one model for both DB and domain starts hurting.

### Level 2 — Pure-Java domain/application, framework inside adapters

```text
HTTP / Spring MVC adapter
          |
          v
Application input port --> Pure Java use case
                              |
                              v
                      OrderStore output port
                              ^
                              |
                   Spring Data JPA adapter
                              |
                        ORM entity / DB
```

Domain and use cases import neither Spring nor JPA. The JPA adapter has its own persistence entity and mapper. Spring Boot remains for bootstrap, controllers, transactions, and infrastructure. This is a **practical, high-value level of isolation** when business rules outlive ORM/framework choices or multiple input/output adapters exist.

Cost: extra interfaces, mappers, models, and transaction-boundary decisions; tests must verify alignment between ORM and domain models. For a trivial CRUD screen, this cost may not pay for itself.

### Level 3 — Boundaries enforced by modules, builds, and architecture tests

Builds on Level 2 by adding **violation prevention**:

```text
:domain         (needs neither Spring nor JPA)
    ^
    |
:application    (depends on :domain)
    ^
    |
:adapters       (depends on :application and :domain)
    ^
    |
:boot           (depends on adapters, configures Spring)
```

Use multi-module Maven/Gradle, Java module boundaries where fitting, package conventions, and ArchUnit/dependency tests. No need to turn into microservices: a **modular monolith** can reach this level.

Level 3 fits multiple teams, large codebases, long lifecycles, frequent inward-import drift, or compliance needs requiring continuous proof of independence. Costs lie in build config, module APIs, packaging, test fixtures, dependency lifecycles, and team coordination.

### Summary comparison

| Criterion | Level 0 | Level 1 | Level 2 | Level 3 |
| --- | --- | --- | --- | --- |
| Pure domain entities | Usually no | Partially possible | Yes | Yes |
| Use case free of Spring imports | Usually no | Usually no | Yes | Yes |
| JPA model separate from domain | Rarely | Optional | Usually yes | Usually yes |
| ORM-independent output ports | Rarely | Possible | Yes | Yes |
| Test business logic without booting Spring | Hard | Depends on code | Straightforward | Straightforward and guarded |
| Swapping ORM/schema spares policy | Low | Medium | Higher | Higher, with checks |
| Upfront cost | Lowest | Low | Medium | Higher |
| Automated blocking of inward imports | No | Minimal | Relies on discipline | Enforceable via build/tests |

These levels form a **spectrum of choices**, not maturity badges to "level up" at any cost. One product can use Level 1 in a simple settings module and Level 2–3 in a critical transactions module. The goal is placing boundaries **where volatility or policy needs protection**, not cloning boilerplate uniformly.

## 4. Deciding by risk and cost of change

Before picking an isolation level, ask:

1. **Are business rules complex and frequently changing?** Multiple states, permissions, pricing/money, concurrency, and policies favor keeping them in framework-independent entities/use cases.
2. **Do multiple channels share the use case?** HTTP, event consumers, CLI, batch, and GraphQL suggest standardizing input boundaries and application results.
3. **Are multiple adapters likely to change?** Swapping ORMs, adding search indexes, partner APIs, or tenant-specific storage makes output ports pay off.
4. **Is JPA lifecycle already distorting business decisions?** Lazy proxies, dirty checking, flush timing, entity-manager state, or driver exceptions signal rising coupling.
5. **Do we need fast, deterministic tests?** If pure-Java use cases run against fake ports in milliseconds, feedback loops shrink dramatically.
6. **How many people/teams edit the codebase?** When inward imports happen repeatedly, Level 3 guards decisions in CI.
7. **Is the mapping cost justified?** For data-centric CRUD with few invariants, a second domain model adds time without improving correctness.
8. **How critical are side effects and reliability?** Payments, reservations, refunds, and access control need clear transaction, idempotency, and infrastructure error contracts.
9. **Are there performance constraints?** Domain mapping must avoid loading huge aggregates for list queries; combine write-side domains with read projections.
10. **Can the team test boundaries properly?** Clean ports with buggy adapter transactions/concurrency still corrupt data.

### Situational selection matrix

| Context | Reasonable starting level | Trigger to raise level |
| --- | --- | --- |
| Short-lived prototype with a few CRUD endpoints | 0–1, controlled | Real business rules, real users, or hard-to-fix data appear |
| Stable internal app, single team, light policy | 1 | Business logic leaks into controllers or ORM lifecycles |
| Core order, enrollment, finance, or reservation systems | 2 | Multiple teams importing inward or governance requirements |
| Multi-channel system with plausible DB/ORM changes | 2 | Build needs to prevent recurring coupling |
| Large modular monolith across multiple teams | Selective 3 | Maintain architecture tests and dependency graphs |
| Query/reporting heavy without complex domain behavior | 1 or dedicated query adapters | Write workflows appear needing explicit domain rules |
| Starting legacy Spring/JPA migration | Move one use case at a time to 2 | No need to rewrite all ORMs/entities at once |

**Pragmatic rule:** choose *the lowest level that still protects invariants and key axes of change*. Measure not by "how many layers the project has," but by edit scope when swapping protocols, rules, ORMs, or databases, and by independent testability.

## 5. End-to-end scenario: changing delivery address before packing

To illustrate Level 2, consider an orders module in a digital platform. **Illustrative** rules:

- **R1:** Customers may edit addresses only on their own orders; never reveal the existence of another customer's order.
- **R2:** Only orders in `PLACED` status may be edited; `PACKING`, `SHIPPED`, and `CANCELLED` may not.
- **R3:** Addresses require non-empty street line, city, and a valid country code per agreed structural rules; this example does not validate real-world postal deliverability.
- **R4:** Customers send `expectedVersion`; if the order changed between viewing and saving, never overwrite.
- **R5:** When reporting `CHANGED`, the address has been updated and committed; version increments by one.
- **R6:** When the address is unchanged, return `UNCHANGED` without triggering new side effects.
- **R7:** Database errors where commit outcome is unknown must be represented differently from definite business rejections.

From these requirements, the use case needs `OrderStore.load(orderId)` and `updateAddressIfVersionMatches(...)`. **They are derived from the use case**, not created simply because the `orders` table has an `address_line1` column.

### Inner-side contracts

| Component | Accepts/returns | Must NOT know |
| --- | --- | --- |
| `DeliveryAddress` | Valid address values, invariant checks | JSON, JPA embedded mappings, column names |
| `Order` | Identity, owner, status, version, change-address behavior | `@Entity`, `EntityManager` |
| `ChangeDeliveryAddress` | Command and result in business terms | `ResponseEntity`, HTTP 409 |
| `OrderStore` | Load order, conditional update with clear postconditions | `JpaRepository`, `Pageable`, SQLSTATE |
| HTTP controller | Routes, auth principal, input/result mapping | SQL queries, locking mechanisms |
| JPA adapter | DB row mapping, conditional update/transaction | Business rules outside the contract |
| Spring configuration | Wires use case and adapters | Must contain no policy deciding order editability |

### 5.1. Example code layout

The following code blocks represent **distinct Java files**. Examples target Java 17+ and a Spring Boot environment using the `jakarta.persistence` namespace; projects on other Spring/JPA generations may use different package APIs and config styles. The goal is demonstrating **contracts and dependency direction**, not providing a full runnable application repository.

```text
com.example.order
  domain/
    DeliveryAddress.java
    Order.java
    OrderStatus.java
    OrderSnapshot.java
  application/
    ChangeAddressCommand.java
    ChangeAddressResult.java
    ChangeDeliveryAddress.java
    ChangeDeliveryAddressHandler.java
    OrderStore.java
  infrastructure/jpa/
    OrderRecord.java
    SpringOrderJpaRepository.java
    OrderRecordMapper.java
    JpaOrderStore.java
  infrastructure/http/
    ChangeAddressController.java
  bootstrap/
    OrderUseCaseConfiguration.java
```

## 6. Pure Java domain: entities that know nothing of JPA

### 6.1. Value object instead of raw strings everywhere

```java
// domain/DeliveryAddress.java
package com.example.order.domain;

import java.util.Objects;

public record DeliveryAddress(
        String line1,
        String city,
        String postalCode,
        String countryCode
) {
    public DeliveryAddress {
        Objects.requireNonNull(line1, "line1");
        Objects.requireNonNull(city, "city");
        Objects.requireNonNull(postalCode, "postalCode");
        Objects.requireNonNull(countryCode, "countryCode");

        line1 = line1.trim();
        city = city.trim();
        postalCode = postalCode.trim();
        countryCode = countryCode.trim().toUpperCase(java.util.Locale.ROOT);

        if (line1.isEmpty() || city.isEmpty()
                || !countryCode.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException("INVALID_DELIVERY_ADDRESS");
        }
    }
}
```

`DeliveryAddress` is an immutable value object. The JPA adapter may store it as four columns, an `@Embeddable`, or JSON; that choice **does not alter** domain validation. Two-letter country strings are an **illustrative structural rule**, not proof of real-world postal delivery.

### 6.2. Domain `Order` with behavior and zero ORM annotations

```java
// domain/OrderStatus.java
package com.example.order.domain;

public enum OrderStatus {
    PLACED, PACKING, SHIPPED, CANCELLED
}
```

```java
// domain/OrderSnapshot.java
package com.example.order.domain;

import java.util.UUID;

public record OrderSnapshot(
        UUID id,
        UUID customerId,
        long version,
        OrderStatus status,
        DeliveryAddress deliveryAddress
) {}
```

```java
// domain/Order.java
package com.example.order.domain;

import java.util.Objects;
import java.util.UUID;

public final class Order {
    public enum AddressChange { CHANGED, UNCHANGED, NOT_ALLOWED }

    private final UUID id;
    private final UUID customerId;
    private final long version;
    private final OrderStatus status;
    private DeliveryAddress deliveryAddress;

    private Order(OrderSnapshot state) {
        this.id = state.id();
        this.customerId = state.customerId();
        this.version = state.version();
        this.status = state.status();
        this.deliveryAddress = state.deliveryAddress();
    }

    public static Order rehydrate(OrderSnapshot state) {
        Objects.requireNonNull(state, "state");
        Objects.requireNonNull(state.id(), "id");
        Objects.requireNonNull(state.customerId(), "customerId");
        Objects.requireNonNull(state.status(), "status");
        Objects.requireNonNull(state.deliveryAddress(), "address");
        if (state.version() < 0 || state.version() == Long.MAX_VALUE) {
            throw new IllegalArgumentException("INVALID_ORDER_VERSION");
        }
        return new Order(state);
    }

    public AddressChange changeDeliveryAddress(DeliveryAddress next) {
        Objects.requireNonNull(next, "next");
        if (status != OrderStatus.PLACED) {
            return AddressChange.NOT_ALLOWED;
        }
        if (deliveryAddress.equals(next)) {
            return AddressChange.UNCHANGED;
        }
        deliveryAddress = next;
        return AddressChange.CHANGED;
    }

    public UUID id() { return id; }
    public UUID customerId() { return customerId; }
    public long version() { return version; }
    public OrderStatus status() { return status; }
    public DeliveryAddress deliveryAddress() { return deliveryAddress; }
}
```

**Notable traits:**

1. The entity guards the `PLACED` rule before changing addresses; controllers/SQL adapters cannot customize the rule arbitrarily.
2. `rehydrate` preserves stored identity and version, validates invariants, and **never emits an "order placed" event** when merely loading.
3. A non-public constructor prevents instantiating an `Order` in an invalid state and patching it manually.
4. The entity imports no `jakarta.persistence.Entity`, `Spring Data`, `HttpServletRequest`, or drivers.
5. `version` is retained to catch lost updates on save; **checking version in the use case alone is insufficient unless the write is atomically conditional**.

`OrderStatus` and `DeliveryAddress` can be modeled differently, provided choices originate from the **domain**, not because the ORM demands a no-arg constructor or public setters.

## 7. Application: input ports, output ports, and use case

### 7.1. Transport-independent input contract

```java
// application/ChangeAddressCommand.java
package com.example.order.application;

import com.example.order.domain.DeliveryAddress;
import java.util.UUID;

public record ChangeAddressCommand(
        UUID orderId,
        UUID actorCustomerId,
        long expectedVersion,
        DeliveryAddress newAddress
) {}
```

```java
// application/ChangeAddressResult.java
package com.example.order.application;

public enum ChangeAddressResult {
    CHANGED,
    UNCHANGED,
    NOT_FOUND,
    CHANGE_NOT_ALLOWED,
    VERSION_CONFLICT
}
```

```java
// application/ChangeDeliveryAddress.java
package com.example.order.application;

public interface ChangeDeliveryAddress {
    ChangeAddressResult handle(ChangeAddressCommand command);
}
```

No `ResponseEntity` or HTTP status codes appear in the result. An HTTP input adapter may use 200/204/404/409; a CLI adapter may use exit codes for the **exact same use case**.

### 7.2. Output port expresses use case needs, not table CRUD

```java
// application/OrderStore.java
package com.example.order.application;

import com.example.order.domain.DeliveryAddress;
import com.example.order.domain.Order;
import java.util.Optional;
import java.util.UUID;

public interface OrderStore {
    Optional<Order> load(UUID orderId);

    enum WriteOutcome { SAVED, PRECONDITION_FAILED }

    // SAVED: address committed and version incremented by one.
    // PRECONDITION_FAILED: not written because version/owner/status
    // at UPDATE time no longer satisfied contract.
    WriteOutcome updateAddressIfVersionMatches(
            UUID orderId,
            UUID customerId,
            long expectedVersion,
            DeliveryAddress next
    );
}
```

The method name states **what must be guaranteed**: write only if the version still matches and the order still permits edits. The interface mandates no SQL, PostgreSQL, JPA, or specific locking syntax.

**Additional contract beyond signatures:** `load` returns a valid domain object; `PRECONDITION_FAILED` wrote nothing in that call; `SAVED` returns only after commit; indeterminate commit errors must be classified separately from definite conflicts. If an adapter cannot prove commit, it **must never return `SAVED` merely because it dispatched the query**.

### 7.3. Use case calls the port, not Spring Data

```java
// application/ChangeDeliveryAddressHandler.java
package com.example.order.application;

import com.example.order.domain.Order;
import java.util.Objects;

public final class ChangeDeliveryAddressHandler
        implements ChangeDeliveryAddress {

    private final OrderStore orders;

    public ChangeDeliveryAddressHandler(OrderStore orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    @Override
    public ChangeAddressResult handle(ChangeAddressCommand command) {
        Objects.requireNonNull(command, "command");
        Objects.requireNonNull(command.orderId(), "orderId");
        Objects.requireNonNull(command.actorCustomerId(), "actorCustomerId");
        Objects.requireNonNull(command.newAddress(), "newAddress");

        if (command.expectedVersion() < 0) {
            return ChangeAddressResult.VERSION_CONFLICT;
        }

        var found = orders.load(command.orderId());
        if (found.isEmpty()) return ChangeAddressResult.NOT_FOUND;

        Order order = found.get();
        // Hide existence of orders not belonging to the actor.
        if (!order.customerId().equals(command.actorCustomerId())) {
            return ChangeAddressResult.NOT_FOUND;
        }
        if (order.version() != command.expectedVersion()) {
            return ChangeAddressResult.VERSION_CONFLICT;
        }

        var outcome = order.changeDeliveryAddress(command.newAddress());
        if (outcome == Order.AddressChange.NOT_ALLOWED) {
            return ChangeAddressResult.CHANGE_NOT_ALLOWED;
        }
        if (outcome == Order.AddressChange.UNCHANGED) {
            return ChangeAddressResult.UNCHANGED;
        }

        var saved = orders.updateAddressIfVersionMatches(
                order.id(),
                order.customerId(),
                order.version(),
                order.deliveryAddress()
        );
        return saved == OrderStore.WriteOutcome.SAVED
                ? ChangeAddressResult.CHANGED
                : ChangeAddressResult.VERSION_CONFLICT;
    }
}
```

**Why check version both after loading and during the write?** Between `load` and write, another transaction may transition the order from `PLACED` to `PACKING`. Checking in the use case only reflects the snapshot already loaded; the **conditional update** in the adapter must re-verify status and version atomically on write to prevent lost updates.

**Limitation of the example:** `UNCHANGED` returns right after loading without executing an atomic comparison against the latest state at write time. If the system demands strict assertions against the freshest snapshot, clarify stronger postconditions in the port. Unclassified infrastructure errors still need an error boundary; for write retries, add idempotency/operation ledgers to reconcile indeterminate commit outcomes.

## 8. JPA lives only in the adapter: separate persistence model and mapper

### 8.1. JPA entity reflects storage shape, never masquerading as the domain entity

```java
// infrastructure/jpa/OrderRecord.java
package com.example.order.infrastructure.jpa;

import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class OrderRecord {
    @Id
    @Column(name = "order_id", nullable = false)
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @Column(name = "status_code", nullable = false)
    private String statusCode;

    @Column(name = "address_line1", nullable = false)
    private String addressLine1;

    @Column(name = "address_city", nullable = false)
    private String addressCity;

    @Column(name = "postal_code", nullable = false)
    private String postalCode;

    @Column(name = "country_code", nullable = false)
    private String countryCode;

    protected OrderRecord() {}  // Required by JPA.

    public UUID getId() { return id; }
    public UUID getCustomerId() { return customerId; }
    public long getVersion() { return version; }
    public String getStatusCode() { return statusCode; }
    public String getAddressLine1() { return addressLine1; }
    public String getAddressCity() { return addressCity; }
    public String getPostalCode() { return postalCode; }
    public String getCountryCode() { return countryCode; }
}
```

`@Entity`, `@Version`, and `@Column` are completely valid **in infrastructure**. They describe JPA mapping and never need to appear on the domain `Order`.

This design intentionally keeps **two models with distinct purposes**:

- `OrderRecord`: persistence entity managed by JPA, matching table columns and `EntityManager` lifecycles.
- `Order`: domain entity restored via factory, carrying behaviors and invariants used by the use case.

Do not create a second database table just because a second domain model exists. They **represent the same data across two boundaries**, just two object types in source code.

### 8.2. Spring Data repository belongs to infrastructure

```java
// infrastructure/jpa/SpringOrderJpaRepository.java
package com.example.order.infrastructure.jpa;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

interface SpringOrderJpaRepository
        extends JpaRepository<OrderRecord, UUID> {
}
```

This interface is **not** the application's `OrderStore`. It exposes JPA APIs for the adapter's internal use. The application never imports `JpaRepository` or `Pageable`. If a read use case needs pagination, define a dedicated `OrderSummaryReader` and let the adapter translate `PageRequest`/`Pageable` in the outer ring.

### 8.3. Mapper converts JPA data to domain models

```java
// infrastructure/jpa/OrderRecordMapper.java
package com.example.order.infrastructure.jpa;

import com.example.order.domain.*;

final class OrderRecordMapper {
    private OrderRecordMapper() {}

    static Order toDomain(OrderRecord row) {
        try {
            var address = new DeliveryAddress(
                    row.getAddressLine1(),
                    row.getAddressCity(),
                    row.getPostalCode(),
                    row.getCountryCode()
            );

            var snapshot = new OrderSnapshot(
                    row.getId(),
                    row.getCustomerId(),
                    row.getVersion(),
                    OrderStatus.valueOf(row.getStatusCode()),
                    address
            );
            return Order.rehydrate(snapshot);
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new InvalidStoredOrderException(ex);
        }
    }
}
```

```java
// infrastructure/jpa/InvalidStoredOrderException.java
package com.example.order.infrastructure.jpa;

final class InvalidStoredOrderException extends RuntimeException {
    InvalidStoredOrderException(Throwable cause) {
        super("INVALID_STORED_ORDER", cause);
    }
}
```

If the DB holds `status_code="R"` unsupported by the domain, or a null address, the mapper **does not** default to `PLACED`. It rejects and forwards the error to the adapter/error boundary; **corrupt data differs from a missing order or bad user input**. In a larger system, this adapter exception should be normalized to a neutral `DataIntegrityFailure` type on the output port contract so infrastructure package types never leak into the application.

**Never call `Order.place()` to restore:** a creation factory may generate new IDs, reset versions, or emit `OrderPlaced`. Loading existing orders requires `rehydrate()` to preserve history without firing new domain events.

## 9. The exact same use case can run on JPA while obeying the Dependency Rule

### 9.1. Persistence adapter implements the output port

```java
// infrastructure/jpa/JpaOrderStore.java
package com.example.order.infrastructure.jpa;

import com.example.order.application.OrderStore;
import com.example.order.domain.DeliveryAddress;
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.Optional;
import java.util.UUID;

@Repository
public class JpaOrderStore implements OrderStore {
    private final SpringOrderJpaRepository jpa;
    private final EntityManager entityManager;

    public JpaOrderStore(
            SpringOrderJpaRepository jpa,
            EntityManager entityManager
    ) {
        this.jpa = jpa;
        this.entityManager = entityManager;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<com.example.order.domain.Order> load(UUID id) {
        return jpa.findById(id).map(OrderRecordMapper::toDomain);
    }

    @Override
    @Transactional
    public WriteOutcome updateAddressIfVersionMatches(
            UUID orderId,
            UUID customerId,
            long expectedVersion,
            DeliveryAddress next
    ) {
        int affected = entityManager.createQuery("""
            update OrderRecord o
               set o.addressLine1 = :line1,
                   o.addressCity = :city,
                   o.postalCode = :postal,
                   o.countryCode = :country,
                   o.version = o.version + 1
             where o.id = :id
               and o.customerId = :customerId
               and o.statusCode = 'PLACED'
               and o.version = :expectedVersion
            """)
            .setParameter("line1", next.line1())
            .setParameter("city", next.city())
            .setParameter("postal", next.postalCode())
            .setParameter("country", next.countryCode())
            .setParameter("id", orderId)
            .setParameter("customerId", customerId)
            .setParameter("expectedVersion", expectedVersion)
            .executeUpdate();

        return affected == 1
                ? WriteOutcome.SAVED
                : WriteOutcome.PRECONDITION_FAILED;
    }
}
```

The exact same pure-Java application service works with this implementation because its constructor takes **`OrderStore`**. Spring simply creates the `JpaOrderStore` bean and injects it into the use case.

**Two JPA caveats requiring extra care:**

1. **JPQL bulk updates bypass managed-entity dirty checking and automatic optimistic `@Version` increments.** Therefore this example **explicitly checks `version = :expectedVersion` and increments `version = version + 1`**. Never assume `@Version` protects bulk updates unless you encode the predicates properly.
2. Bulk updates can also leave the **first-level persistence context stale** if the same transaction already loaded `OrderRecord` before running the bulk update. Here `load` and `update` run in **two short transactions** and pass a detached domain snapshot out of the persistence context; when combining multiple operations in one transaction, use `clear`/refresh or update managed entities with appropriate versioning.

**Atomicity here covers a single `orders` record via one conditional `UPDATE`.** `load` and `update` do not share a transaction, yet the predicates inside `UPDATE` protect the listed invariants for that single row. If a use case needs to **update the order, write an audit log, and record an outbox atomically**, this alone is insufficient: establish a shared transaction boundary via a Unit of Work or transaction decorator, covered below.

### 9.2. Distinguish "statement succeeded" from "commit confirmed"

`updateAddressIfVersionMatches` is invoked through a Spring transaction proxy from outside the bean. `@Transactional` typically starts the transaction at the proxy, runs the method, and commits before returning to the caller. **Returning `SAVED` inside the method body does not prove the DB committed; only after the proxy call finishes normally does the "committed" postcondition hold.**

If connectivity drops right around `COMMIT`, whether the transaction wrote may be unknown. Systems needing reliable retries must define **outcome unknown** and reconcile idempotency at the adapter/transaction boundary; never catch every exception and return `PRECONDITION_FAILED` or "unchanged."

### 9.3. Keep adapters narrowly bounded without leaking Spring Data inward

| What belongs in the adapter | What must NOT enter application |
| --- | --- |
| `@Repository`, `EntityManager`, Spring Data queries | Importing `JpaRepository` into use cases |
| Mapping `OrderRecord -> Order` | Taking `OrderRecord` as input command |
| Conditional updates, transaction config | Constructing JPQL strings in interactors |
| Translating driver/framework errors to contract | Catching `DataIntegrityViolationException` directly |
| Managing lazy loading within the boundary | Relying on HTTP request open-session-in-view |
| Controlled metrics and sanitized logs | Returning stack traces or SQLSTATE to callers |

An application can **keep Spring Boot intact** while still isolating domain/application. Isolating frameworks does not mean giving up framework strengths in the outer rings.

## 10. Composition root: Spring instantiates objects; application needs no `@Service`

At isolation Level 2, `ChangeDeliveryAddressHandler` is a plain Java class. To let Spring Boot wire it, declare a bean in the outer ring:

```java
// bootstrap/OrderUseCaseConfiguration.java
package com.example.order.bootstrap;

import com.example.order.application.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderUseCaseConfiguration {

    @Bean
    ChangeDeliveryAddress changeDeliveryAddress(OrderStore store) {
        return new ChangeDeliveryAddressHandler(store);
    }
}
```

Spring creates `JpaOrderStore` via `@Repository`; the configuration class receives the bean via the `OrderStore` interface and injects it into the handler's constructor. This avoids putting `@Component` or `@Service` on application classes.

**This does not mean dependency injection requires XML, annotations, or a framework.** Plain Java tests simply call `new ChangeDeliveryAddressHandler(fakeStore)`. The Spring container is merely **the composition root of the running application**, picking concrete adapters for the runtime environment.

When multiple `OrderStore` implementations exist (JPA, partner API, fake, or cache), the composition root selects the bean via config, qualifiers, profiles, or explicit rules. **Never put a `switch(environment)` inside a use case** calling `new JpaOrderStore(...)`.

### Role of auto-configuration

Spring Boot auto-configuration is helpful for datasources, transaction managers, MVC, and observability. Keeping auto-configuration in the **outer ring** lets you benefit without dragging it into the domain. Even if startup fails due to a missing database, the application core can still be unit-tested.

**You do not immediately have to split framework config into a separate build project.** Even inside one Spring Boot app, configuration classes in a `bootstrap` package paired with sound dependency structure deliver real value.

## 11. Spring MVC controller translates HTTP to commands, not a second domain service

The controller receives HTTP requests, trusted identity from Spring Security, and request DTOs. It parses version/headers and maps business outcomes to HTTP statuses.

```java
// infrastructure/http/ChangeAddressController.java
package com.example.order.infrastructure.http;

import com.example.order.application.*;
import com.example.order.domain.DeliveryAddress;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

import java.util.Map;
import java.util.UUID;

// Custom principal example: security filter must populate this exact type.
record CustomerPrincipal(UUID customerId) {}

record ChangeAddressBody(
        String line1,
        String city,
        String postalCode,
        String countryCode
) {}

@RestController
@RequestMapping("/orders")
public class ChangeAddressController {
    private final ChangeDeliveryAddress useCase;

    public ChangeAddressController(ChangeDeliveryAddress useCase) {
        this.useCase = useCase;
    }

    @PatchMapping("/{orderId}/delivery-address")
    public ResponseEntity<?> update(
            @PathVariable UUID orderId,
            @RequestHeader("X-Expected-Version") long expectedVersion,
            @AuthenticationPrincipal CustomerPrincipal principal,
            @RequestBody ChangeAddressBody body
    ) {
        if (principal == null) {
            return ResponseEntity.status(401)
                    .body(Map.of("code", "UNAUTHENTICATED"));
        }
        if (body == null || body.line1() == null
                || body.city() == null || body.postalCode() == null
                || body.countryCode() == null) {
            return ResponseEntity.badRequest()
                    .body(Map.of("code", "INVALID_ADDRESS"));
        }

        DeliveryAddress address;
        try {
            address = new DeliveryAddress(
                    body.line1(),
                    body.city(),
                    body.postalCode(),
                    body.countryCode()
            );
        } catch (IllegalArgumentException ex) {
            return ResponseEntity.badRequest()
                    .body(Map.of("code", "INVALID_ADDRESS"));
        }

        var result = useCase.handle(new ChangeAddressCommand(
                orderId,
                principal.customerId(),
                expectedVersion,
                address
        ));

        return switch (result) {
            case CHANGED, UNCHANGED ->
                ResponseEntity.ok(Map.of("code", result.name()));
            case NOT_FOUND ->
                ResponseEntity.status(404)
                        .body(Map.of("code", result.name()));
            case CHANGE_NOT_ALLOWED, VERSION_CONFLICT ->
                ResponseEntity.status(409)
                        .body(Map.of("code", result.name()));
        };
    }
}
```

**Illustrative limitation:** `CustomerPrincipal` here is not a type Spring Security generates automatically. A real app must configure an authentication filter/converter supplying the verified customer identity. Never read a self-asserted `customerId` from the JSON body and treat it as a trusted actor.

`X-Expected-Version` is a **lesson-specific header convention**; APIs can use HTTP `ETag`/`If-Match` instead, following conditional-request semantics accurately (often returning `412 Precondition Failed`). For inputs that fail HTTP framework parsing, a global exception handler should produce a safe 400 response.

The controller **never** reads `OrderRecord`, calls `EntityManager`, inspects `PLACED` status, or decides locks. Domain behavior lives in `Order`/the use case, while transactions and persistence live in the adapter. The exact same use case can be triggered by a scheduler or message consumer using a different input adapter.

### Infrastructure errors must never turn into business errors

A database timeout may occur when `JpaOrderStore.updateAddressIfVersionMatches` executes. The controller must never catch all `DataAccessException` instances and return `VERSION_CONFLICT`: **conflict means the call definitely did not write**, whereas a timeout after sending `COMMIT` may already have written.

This lesson intentionally omits a full error taxonomy to stay focused on **framework isolation levels**. When a product needs retries/idempotency, add neutral exceptions/results such as `StorageUnavailable` and `OutcomeUnknown` to the application contract; let the JPA/transaction adapter classify errors by **evidence**, and let the API error boundary map them to 503 or agreed protocol codes.

## 12. JPA lifecycle: where framework coupling hides behind plain-looking "objects"

### 12.1. Managed, detached, dirty checking

In JPA, the persistence context tracks managed objects. Modifying properties on a managed entity inside a transaction lets the ORM detect changes and flush SQL automatically. **That is a persistence convenience**, not a business rule.

If a use case wants pure domain objects, convert `OrderRecord` into `Order` before leaving the adapter. Then:

- Domain does not depend on an open session.
- Reading entities never triggers hidden SQL through lazy getters.
- Mutating `Order` in memory **does not silently write to the DB**; an explicit output port with a clear contract must be invoked.
- Unit tests need neither `EntityManager` nor Spring transactions.

If you use one object as both JPA entity and domain entity at isolation Level 1, thoroughly test **dirty checking, detach/merge, cascades, versioning, and lifecycles**. Plain JUnit tests calling methods on an object do not prove how it behaves once managed and flushed/committed.

### 12.2. Lazy loading and Open Session in View

A JPA association may be configured as lazy. If a controller or JSON serializer touches it after the transaction ends, it can trigger unintended queries, fail on a closed session, or cause N+1 queries.

**Never design a use case that relies on the HTTP request keeping the persistence context open.** At Level 2, the adapter loads all data required to restore the **aggregate** and returns a pure domain model. For screens listing many orders, use read projections instead of hydrating 100 heavy aggregates.

If Open Session/EntityManager in View is active in some Spring Boot setups, explicitly evaluate its effects and scope. **Never rely on framework-version defaults** to decide whether controllers may touch lazy fields. Disabling that feature in tests quickly reveals leaking boundaries.

### 12.3. N+1 queries and projections

Listing query example:

```java
// Unsuitable if each order triggers lazy-loading 50 lines:
for (var orderRecord : jpa.findAll()) {
    count += orderRecord.getLines().size();
}
```

When an adapter needs line counts or order history summaries, consider:

- Query projections returning only required fields.
- Fetch joins, entity graphs, or batch fetching where appropriate after measuring query counts.
- Dedicated read models for reporting/search.
- Hydrating full aggregates **only when the use case truly needs aggregate behavior**.

**You do not need full entity mapping everywhere.** Separating write-side domain models from read projections is a pragmatic option without forcing heavy CQRS.

### 12.4. `equals`, `hashCode`, and proxies

JPA entities have identity and proxy semantics different from domain value objects. If `equals` uses mutable fields, putting an entity in a `HashSet` and mutating a field breaks set invariants. If comparing by ID, account for when IDs are assigned and proxy subclasses.

At isolation Level 2, `DeliveryAddress` uses record value equality, while `Order` has explicit UUID identity. JPA's `OrderRecord` belongs to infrastructure and follows ORM equality requirements. **Never copy a persistence entity's `equals` implementation into the domain out of convenience.**

## 13. `@Transactional` is the biggest trade-off when picking isolation level

At Level 1, `@Transactional` on an application service is familiar and reasonable when the team accepts Spring as part of the application API:

```java
@Service
public class ConfirmEnrollmentService {
    @Transactional
    public void confirm(UUID enrollmentId) {
        // Multiple JPA repositories join the same transaction
        // if configured with matching transaction manager/propagation.
    }
}
```

At Level 2, this annotation should not force a pure-Java use case to import Spring. Options include:

1. **Transaction inside an atomic adapter**: like `JpaOrderStore.updateAddressIfVersionMatches`, sufficient for a single-row write with clear postconditions.
2. **Transaction decorator in the outer ring**: wraps `ChangeDeliveryAddress`/use case via an object implementing the input port, using `TransactionTemplate` or infrastructure annotations to open the transaction.
3. **Unit of Work port**: application specifies that multiple output adapters must commit together; infrastructure supplies transaction-scoped repositories.
4. **A transactional Spring application service**: pragmatic Level 1 when extraction cost is unwarranted; document the trade-off explicitly.

### 13.1. Transaction decorator keeps annotations in the outer ring

```java
// infrastructure/tx/TransactionalChangeAddress.java
package com.example.order.infrastructure.tx;

import com.example.order.application.*;
import org.springframework.transaction.support.TransactionTemplate;

public final class TransactionalChangeAddress
        implements ChangeDeliveryAddress {

    private final ChangeDeliveryAddress delegate;
    private final TransactionTemplate transactions;

    public TransactionalChangeAddress(
            ChangeDeliveryAddress delegate,
            TransactionTemplate transactions
    ) {
        this.delegate = delegate;
        this.transactions = transactions;
    }

    @Override
    public ChangeAddressResult handle(ChangeAddressCommand command) {
        return transactions.execute(status -> delegate.handle(command));
    }
}
```

Wiring when `load` and `update` genuinely need to run in **one transaction**:

```java
// bootstrap/OrderUseCaseConfiguration.java (variant replacing Section 10 bean)
@Bean
ChangeDeliveryAddress changeDeliveryAddress(
        OrderStore orders,
        TransactionTemplate transactionTemplate
) {
    var core = new ChangeDeliveryAddressHandler(orders);
    return new TransactionalChangeAddress(core, transactionTemplate);
}
```

**Do not register both beans under the same name simultaneously** when copying examples into a project; these are **mutually exclusive alternatives**. When the transaction decorator runs, repository methods using matching default propagation can join the outer transaction **provided** they share the same transaction manager and datasource.

**Important limitation of this snippet:** the decorator uses the rule "callback returns normally -> commit." That works only if every result-returning branch **performed no writes needing rollback**, or transactions are designed accordingly. If a use case performs partial writes and then returns `CAPACITY_UNAVAILABLE` as a union value, mark rollback-only explicitly rather than committing every non-throwing branch by default. Furthermore, JPQL bulk updates must be coordinated with the outer transaction's persistence context; review `JpaOrderStore` in Section 9 before applying the decorator.

### 13.2. Spring AOP/proxies can prevent annotations from running as expected

Cases to verify:

- An internal call from one method to another `@Transactional` method **on `this`** usually bypasses the proxy under standard proxy-based AOP.
- Annotations on objects not managed by Spring, instantiated with `new` outside the container, or on un-interceptable methods create no transactions.
- Propagation like `REQUIRES_NEW` starts a separate transaction whose commit persists even if the outer transaction rolls back.
- With multiple datasources/transaction managers, sharing an HTTP request does **not** guarantee they share one transaction.
- Successful `flush` does not mean **commit is confirmed**.
- Default rollback rules for certain/checked exceptions depend on transaction configuration; document the contract rather than guessing.

**Real tests should verify transaction behavior**, not merely assert a class carries `@Transactional`. Keeping imports clean is necessary, yet proper transaction wiring is what preserves invariants.

### 13.3. Distinguish transaction isolation levels

Setting `@Transactional(isolation = ...)` is a **choice of the transaction adapter/framework** to enforce required consistency. You cannot claim a domain is more architecturally isolated simply because you raised transaction isolation.

| Problem | Right-oriented solution |
| --- | --- |
| Many callers racing for the last seat | Conditional updates/locks/constraints in adapter, concurrency tests |
| Order lost updates | `expectedVersion` + conditional write/`@Version` with matching semantics |
| Consistent snapshot across multiple tables | Appropriate transaction isolation/snapshot |
| Multiple adapters writing the same DB | Shared UoW/transaction manager and shared transaction context |
| Two databases/services | Saga/outbox/idempotency; never assume local ACID spans both |
| Isolating application from Spring | Ports, pure domain, adapters, module boundaries |

A sound design answers **both axes**: where code depends on technology, and which mechanism guarantees data consistency.

## 14. Splitting out a persistence entity does not always improve maintainability

A dedicated mapper pays off when:

- Domain entities have rich invariants, state transitions, and value objects;
- JPA lazy proxies, cascades, or entity listeners are distorting logic;
- Aggregate shapes do not align with table schemas;
- Multiple adapters or interfaces invoke the same use case;
- ORM entities contain fields that must never leak to the domain;
- Historical data requires validated rehydration and migrations;
- Infrastructure-free policy testing is an important goal.

Yet mappers carry costs too:

- Field duplication between `OrderRecord` and `Order`.
- Mapping tests needed for nullability, enums, `BigDecimal`, UTC times, and child relations.
- For huge aggregates, full mapping increases allocations and query work.
- Persistence updates do not happen automatically when domain objects mutate; explicit save ports are required.
- When schema and domain **legitimately change together**, both models need edits.

Therefore, a small app whose entities mostly store and display data can keep `@Entity` and business methods together at Level 1. Simply **acknowledge clearly** that the domain depends on Jakarta Persistence, while still keeping HTTP controllers, repository queries, and SQL exceptions out of business rules.

### A middle ground: JPA entity with domain behavior

```java
// Level 1 can be acceptable when complexity is low.
@Entity
class EnrollmentEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private Status status;

    protected EnrollmentEntity() {}

    void confirm() {
        if (status != Status.PENDING) {
            throw new IllegalStateException("NOT_PENDING");
        }
        status = Status.CONFIRMED;
    }
}
```

This is **not a framework-free domain** because `@Entity` sits directly on the behavioral object, yet it is far better than letting controllers mutate `status` directly or letting repositories perform unguarded transitions. As policies grow, you can extract a pure domain model incrementally while leaving the database untouched.

**Do not treat "every JPA entity must be an anemic model" as gospel.** The real issue is whether coupling serves your needs and testability, or forces policies to bend around ORM lifecycles.

## 15. Data and errors must not smuggle frameworks into output ports

### 15.1. Avoid passing `Pageable`, `Specification`, or JPA entities into application

An interface like this looks convenient early on:

```java
// Clear coupling to Spring Data:
Page<OrderRecord> listForCustomer(
        UUID customerId,
        Pageable pageable,
        Specification<OrderRecord> filter
);
```

The use case must now understand `Page`, `Pageable`, `Specification`, and `OrderRecord`. Switching to another DB API, Elasticsearch, or a test fake forces the application to simulate Spring Data concepts.

A read port speaks its own language:

```java
// application/OrderSummaryReader.java
public interface OrderSummaryReader {
    OrderSummaryPage listForCustomer(
            UUID customerId,
            int limit,
            String cursor
    );
}

// OrderSummaryPage/OrderSummary are application records:
// orderId, status, placedAt, total, nextCursor; never ORM entities.
```

The adapter uses `PageRequest`, projection queries, cursor decoders, or custom DSLs in the outer ring; the read port contract specifies **sort order, page size bounds, consistency expectations, and cursor semantics** whenever those affect users.

### 15.2. Meaningful database error mapping

| Event inside JPA adapter | Application meaning | What NOT to do |
| --- | --- | --- |
| `findById` finds no row | Order not found | Turn into connection or corrupt-data error |
| Conditional `UPDATE` affects 0 rows | Precondition no longer matched on write | Always claim "order does not exist" |
| Confirmed optimistic lock failure | Concurrent modification; this call did not write | Lump with indeterminate commit timeout |
| Unique index violation on known business constraint | Can map to conflict **after verifying** | Catch every `DataIntegrityViolationException` as 409 |
| Database unavailable before decision | Operational error to handle separately | Return `NOT_FOUND` or `INVALID_INPUT` |
| Lost response around `COMMIT` | Outcome may be indeterminate | Assert definite rollback |
| Row holds invalid enum/value | Data/mapping integrity error | Silently default to a valid status |
| Mapper programming bug | Bug, outer error boundary | Mask everything as a business error |

Error translation is not just swapping exception classes: adapters must preserve **certainty about side effects**. This matters even more for payments, enrollment confirmations, or event emission.

### 15.3. Do not treat `@Transactional(readOnly = true)` as a promise of "cannot write"

The `readOnly` hint helps transaction managers/ORMs optimize, yet must not be relied on as an **absolute authorization or data-protection boundary**. Database privileges, separated command/query ports, behavioral tests, and proper transaction configuration are still required.

## 16. Testing by isolation level: verify what is actually being protected

Isolating frameworks enables **fast, accurate policy testing**, without eliminating JPA integration tests.

| Test layer | Boots Spring context? | What it must prove |
| --- | --- | --- |
| **Domain tests** | No | Entities/value objects enforce invariants |
| **Use-case unit tests** | No | Proper orchestration of output ports and business results |
| **Mapper tests** | Not needed | Enums/nulls/`BigDecimal`/timestamps map accurately; bad data rejected |
| **JPA adapter tests** | Yes, slice or full integration | ORM mapping, transactions, optimistic locking, real SQL |
| **HTTP adapter tests** | Can be MVC slice | Auth, DTOs, status mapping, input validation |
| **Architecture tests** | No app startup needed | No inward-violating imports into application/domain |
| **E2E/contract tests** | App + needed infra | Real business outcomes, security, concurrency, outbox |
| **Migration tests** | Database/schema fixtures | Historical data still rehydrates meaningfully |

### 16.1. Use case unit tests with fake/mock output ports

A JUnit/Mockito test needs plain Java objects only, with no `@SpringBootTest`:

```java
// application test (illustrative JUnit 5 + Mockito)
import com.example.order.application.*;
import com.example.order.domain.*;
import org.junit.jupiter.api.Test;

import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class ChangeDeliveryAddressHandlerTest {
    @Test
    void packingOrderCannotBeChanged() {
        var orderId = UUID.randomUUID();
        var customerId = UUID.randomUUID();
        var original = new DeliveryAddress(
                "10 Main St", "Ha Noi", "", "VN"
        );
        var order = Order.rehydrate(new OrderSnapshot(
                orderId,
                customerId,
                7,
                OrderStatus.PACKING,
                original
        ));

        OrderStore store = mock(OrderStore.class);
        when(store.load(orderId)).thenReturn(Optional.of(order));

        var handler = new ChangeDeliveryAddressHandler(store);
        var next = new DeliveryAddress(
                "20 New St", "Ha Noi", "", "VN"
        );
        var outcome = handler.handle(new ChangeAddressCommand(
                orderId, customerId, 7, next
        ));

        assertEquals(
                ChangeAddressResult.CHANGE_NOT_ALLOWED,
                outcome
        );
        verify(store).load(orderId);
        verifyNoMoreInteractions(store);
    }
}
```

This test demonstrates **zero Spring context**, zero SQL, and asserts what users care about: **a packing order cannot change its address and triggers no write**.

It does **not prove** the JPQL conditional update actually stops lost updates; a mock can return `SAVED` even when the production DB implementation is broken. That belongs to adapter/integration tests.

### 16.2. Testing the persistence adapter against a real database

At a minimum, verify:

1. Seed `OrderRecord` `PLACED`, version 7; maps to valid `Order`.
2. Write address with version 7 -> one row updated, version becomes 8.
3. Write again with version 7 -> `PRECONDITION_FAILED`, no overwrite.
4. Change status to `PACKING` between load and write -> 0 rows updated, address unchanged.
5. Stored row has unknown status -> mapper rejects it, **not** treated as `NOT_FOUND`.
6. Inject commit failure and verify adapter reports indeterminate outcome properly.
7. Two concurrent connections update the same version -> at most one succeeds; test under real isolation.
8. Verify bulk updates leave no stale managed state to flush or read back falsely.
9. With multiple tables/outbox, fail a late step to verify full UoW rollback atomicity.

`@DataJpaTest` helps test mappings/repositories, yet slice tests often auto-rollback after each test. To prove **real commits, multi-transaction interleaving, and connection failures**, use proper integration setups rather than inferring from auto-rolling-back tests. Testcontainers or an isolated test DB matching the production engine works well where supported.

**A JPA warning:** never rely on H2 or an in-memory database to certify concurrency semantics of PostgreSQL/MySQL. For invariants relying on locks, isolation levels, or SQL dialects, test on the target engine.

### 16.3. Controller tests ensure adapters never spoof inputs

With `@WebMvcTest` or appropriate HTTP tests, fake the input port and verify:

- Principal comes from authentication middleware, not `customerId` in the body;
- Invalid version header or input format -> 400 without calling the use case;
- `NOT_FOUND` -> 404, `VERSION_CONFLICT` -> 409 or 412 per API contract;
- Infrastructure exceptions never leak SQL/stack traces;
- Handlers never call repositories/JPA directly upon receiving requests.

These tests guard the protocol, **never replacing** domain/application tests.

## 17. Enforcing dependency direction with ArchUnit and build modules

An architecture test can inspect Java bytecode:

```java
// architecture test: ArchUnit illustration
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class DependencyRuleTest {

    @Test
    void coreMustNotDependOnSpringOrInfrastructure() {
        var classes = new ClassFileImporter()
                .importPackages("com.example.order");

        noClasses()
            .that().resideInAnyPackage(
                "..domain..",
                "..application.."
            )
            .should().dependOnClassesThat().resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "..infrastructure..",
                "..bootstrap.."
            )
            .check(classes);
    }
}
```

This test provides a **technical guardrail**, yet requires configuring package rules, accepted library exceptions, and CI integration properly. Never claim classes in a `domain` package are automatically framework-free: bytecode dependencies are what count.

### Multi-module builds let the compiler enforce rules

```text
domain        -> Java standard library (+ approved domain libraries)
application   -> domain
adapters      -> application + domain + Spring/JPA adapters
boot          -> adapters + application + domain + Spring Boot runtime
```

Forbid `domain` or `application` from depending on `adapters`. This turns many inward-violating imports into **compile errors** rather than review catches. If multi-module overhead isn't justified yet, package rules + architecture tests in a single module still add solid value.

**Do not create multiple modules just to "look like Clean Architecture"** if team coordination or test-fixture/version overhead outweighs benefits. The goal is lowering the cost of changing policy and infrastructure.

## 18. Performance cost and avoiding overengineering

Good isolation does not mean pushing every object through the exact same pipeline.

### Map where behavior lives

- Critical write use cases should operate on **aggregates holding full invariants**.
- JPA adapters can load needed data inside a transaction and map into the domain.
- Value objects like `Money`, `DeliveryAddress`, and `OrderStatus` are restored via factories.
- Avoid "half-valid" domain objects caused by unloaded lazy associations or silently defaulted nulls.

### Use projections where only display data is needed

- Order listings: return ID, status, total, date—no need to hydrate full `Order` aggregates.
- Reports/analytics: dedicated query projections, views, or read models.
- Search: outer adapters return results matching input contracts without letting the domain import search-engine query DSLs.

A hybrid design works well: **pure domain for important write paths**, and **simple DTO/projections for read paths** via interface-adapter/application read contracts. Heavy CQRS is unnecessary unless clearly valuable.

### Observability and operations also belong to adapters

HTTP tracing, metrics, transaction timers, slow-query logs, connection-pool health, and correlation IDs can live in Spring filters/interceptors/AOP and infrastructure. They should not require sprinkling annotations across every domain entity.

**Beware "automatic" aspects:** logging aspects must never log PII, payment details, or access tokens; retry aspects must never replay side-effecting calls on unknown outcomes without idempotency.

## 19. Roadmap for raising isolation from a legacy Spring Boot app

You do not need to rewrite every controller, entity, and repository at once.

1. **Pick one high-risk behavior:** e.g., `ChangeDeliveryAddress`, enrollment confirmation, or tuition calculation.
2. **Document business rules and outcomes:** actor, ownership, statuses, `expectedVersion`, postconditions, operational errors.
3. **Write unit tests capturing current behavior** before refactoring; clarify ambiguities with domain owners.
4. **Introduce input port/result interfaces** so controllers stop deciding policy.
5. **Define an output port from use case needs** rather than cloning all `JpaRepository`/CRUD methods.
6. **Extract domain value objects/entities** out of JPA code where rules deserve protection. Not every data class must be split.
7. **Move JPA mapping into the persistence adapter**; guard against nulls, unknown enums, versions, and transaction semantics.
8. **Wire at the composition root**; Spring Boot still powers adapters while the handler stays plain Java.
9. **Test by boundary:** domain/unit, mapper/JPA integration, HTTP/security, architecture rules.
10. **Apply proper conditional updates/transactions** when moving from dirty checking to explicit saves so optimistic locking isn't lost.
11. **Migrate legacy callers:** verify no other controller or adapter updates orders bypassing rules or version checks.
12. **Observe before and after:** conflict rates, rollbacks, p95 latency, query counts, CPU, memory, traces, and mapper failures.
13. **Add build-level modules only** when inward imports or multi-team ownership make the benefit clear.
14. **Keep deployment/migration rollback paths** if modifying data schemas or transaction propagation.

### Warning when old and new write paths coexist

If an old path updates `orders.status_code` without incrementing `version` while the new path relies on `expectedVersion`, lost updates can happen. Every writer must honor the same optimistic locking and transaction conventions. **Isolating the application from JPA does not automatically make the database consistent.**

A safe migration strategy keeps the existing schema, introduces the new adapter and equivalence tests first, and swaps deeper infrastructure afterward. Never refactor business logic, switch databases, and break public APIs simultaneously without strong verification.

## 20. Common anti-patterns and misconceptions

| Sign | Real issue | Fix |
| --- | --- | --- |
| Domain imports `EntityManager`, `ResponseEntity` | Policy depends on framework | Isolate ports/protocol models in adapters |
| Putting `@Entity` on every domain object because Spring is present | Domain model bent by ORM rules | Use only when trade-off is accepted; split if coupling hurts |
| "Clean Architecture = zero annotations anywhere" | Dogmatic, inflates boilerplate | Pick isolation level by cost of change |
| Controller calls `JpaRepository` to update state | Rules scatter, bypassing use cases | Controller calls input port |
| Use case returns `Page<OrderRecord>` | JPA shape leaks into application | Read projection + dedicated pagination contract |
| Mapper writes `statusCode ?? PLACED` | Turns corrupt data into wrong business state | Reject or run deliberate data migration |
| Mutating domain object and expecting JPA auto-save | Object is detached from persistence context | Explicit output port with clear postconditions |
| Assuming `@Version` guards JPQL bulk updates | Bulk DML skips automatic versioning | Explicit CAS/increment or managed entity updates |
| `@Transactional` on self-invoked `this` method | Proxy may not intercept | Place boundary on managed bean/decorator and test |
| Multiple `REQUIRES_NEW` calls in one use case | Unexpected partial commits | Unified UoW/propagation design |
| Hiding lazy loading behind Open Session in View | Surprise queries/N+1, HTTP coupling | Load/map inside adapters and projections |
| Committing every callback branch that resolves | Business rejections may leave partial writes | Explicit commit/rollback decisions for staged writes |
| Mocking `save()` without testing real DB | Does not prove concurrency or transactions | Integration/contract tests on target engine |
| Splitting into microservices just for "isolation" | Unneeded distributed overhead | Modular monolith/ports inside one process |
| One port per getter/setter | Heavy boilerplate with zero business meaning | Design around capabilities/use cases |
| Swapping databases before clarifying domain rules | Relocates coupling without fixing rules | Extract policies and contracts first |
| Auto-retrying every write failure | Side effects may already have committed | Distinguish indeterminate outcomes and use idempotency |

## 21. Pre-merge checklist for chosen isolation level

| Question | Acceptance evidence |
| --- | --- |
| Is the rationale for Level 1, 2, or 3 stated? | Risks/costs documented, not chosen out of fashion |
| Can use cases run without a Spring context? | Yes for Levels 2–3; plain JUnit tests |
| Does the domain depend on ORM lifecycles? | If yes, explicitly accepted and thoroughly tested |
| Does the adapter validate JPA data into valid domain objects? | Mapper rejects bad enums/nulls rather than defaulting |
| Are input ports HTTP-free and output ports JPA-free? | No `ResponseEntity`/`Pageable`/`OrderRecord` returned |
| Who wires dependencies? | Spring configuration/composition root in outer ring |
| Do transactions cover operations requiring atomicity? | Commit/rollback and propagation tested |
| Do JPQL bulk updates guard CAS/version explicitly? | Not trusting `@Version` blindly |
| Have lazy loading and N+1 been evaluated? | Query count tests and bounded loading |
| Are conflicts separated from indeterminate commits? | Driver errors not lumped into business 409s |
| Are HTTP/auth principals verified reliably? | Principals from Security config, never request bodies |
| Are architecture tests or build guards active? | Matching the chosen isolation level |
| Does swapping an adapter spare the domain? | Verified criteria and contract tests |
| Is legacy code/old write path addressed? | Use-case migration plan and version protection |
| Do we know why we are NOT splitting further? | Evaluated mapping cost and team needs |

## 22. Practice exercises

**Exercise A — Choosing an isolation level.** An internal product-catalog app has eight CRUD endpoints, a two-person team, and no complex transactions. Do you choose Level 1 or Level 3? Justify using mapping cost, volatility, test speed, and inward-import risk.

**Exercise B — Classifying dependencies.** Inside `application/ApproveRefundService` are `@Service`, `@Transactional`, `JpaRepository<RefundJpaEntity>`, and `ResponseEntity`. Classify each by cost of change and propose a Level 2 version with input port, output port, and infrastructure adapter.

**Exercise C — Bulk updates and optimistic locking.** `OrderRecord` uses `@Version`, yet the adapter executes a JPQL bulk address update with no version predicate. Two staff members edit an order concurrently. Write the update/reconciliation condition to prevent lost updates, and explain why JPA's `@Version` does not automatically protect this bulk update.

**Exercise D — Proxies and transactions.** A Spring service calls `this.doConfirm()`, where `doConfirm()` has `@Transactional`. Explain why no transaction may start under common proxy configurations, propose a Spring-managed boundary, and write an integration test to prove it.

**Exercise E — Faulty mapper.** The database contains `status_code="UNKNOWN"` and a null address. The JPA adapter currently builds an `Order` with `PLACED` and empty strings to avoid throwing. Describe the business fallout, how to classify corrupt data, and a migration strategy that avoids silently altering history.

**Exercise F — Lazy loading and N+1.** An order-listing endpoint loads 100 `OrderRecord` rows and calls `getLines()` on each during JSON serialization. Design a read projection, query-count assertion, and explain why the domain should not depend on Open Session in View.

**Exercise G — Adding a channel.** The same address-change goal must run from HTTP and a message consumer. Design two inbound adapters sharing `ChangeDeliveryAddress`, how trusted actors are supplied, and how outcomes map per protocol.

**Exercise H — Multi-adapter transaction.** An enrollment-confirmation use case must increment capacity, save enrollment status, and write an outbox record. Why is having three adapters each use `@Transactional(REQUIRES_NEW)` wrong? Propose a shared UoW or properly scoped transaction decorator, and design a test where an outbox error rolls back everything.

**Exercise I — Architecture rule.** Write an ArchUnit rule blocking domain/application from importing `org.springframework..`, `jakarta.persistence..`, and `..infrastructure..`. Name one thing that rule cannot prove (e.g., transaction commits or security).

**Exercise J — Legacy roadmap.** A team has 40 JPA entities, 25 services, and controllers calling repositories directly. Plan migrating the **two highest-risk use cases** to Level 2 first, keeping the existing schema, verifying regression tests, and deferring Level 3 until warranted.

### Self-check questions

1. How does framework isolation differ from transaction isolation?
2. Can an `@Entity`-annotated domain class hold good behavior? Why does a trade-off still exist?
3. Under the Dependency Rule, who owns the `OrderStore` interface and who implements it?
4. Why distinguish import direction from runtime call direction?
5. When does `OrderRecord -> Order` mapping pay off, and when is it unnecessary overhead?
6. Why does `@Version` not automatically protect a JPQL bulk update?
7. Why is seeing `@Transactional` in source code not proof that a transaction actually runs?
8. When Spring bootstraps a pure-Java use case, which component selects `JpaOrderStore`?
9. Why can lazy proxies/OSIV couple controllers to the domain?
10. When should you create a dedicated read projection instead of hydrating full domain aggregates?
11. What do fake-port unit tests prove, and what do JPA integration tests prove?
12. In a single Java module, which part of the Dependency Rule can ArchUnit protect?
13. When spanning multiple databases, does `@Transactional` guarantee atomic cross-DB commits?
14. What costs can "maximum separation" impose on a small product?
15. What must remain unchanged when replacing Spring Data JPA with another storage adapter?

## 23. Conclusion

**Choosing the right level of isolation when using Spring Boot, JPA, or similar frameworks** is a problem of managing **dependencies and cost of change**, not a contest to eliminate annotations. For low-policy CRUD modules, Spring services with JPA entities can be pragmatic. When business logic outweighs frameworks, shift to a **pure domain/use case**, goal-oriented output ports, and JPA adapters owning mapping, transactions, and infrastructure errors. In large systems, add module boundaries and architecture tests so dependency direction stays continuously enforced.

Spring Boot continues to play a vital role in the **composition root, HTTP adapters, security, dependency injection, and observability**; JPA remains useful inside **persistence adapters**. What must be protected is the **Dependency Rule and business semantics**: entities are not driven by the ORM, use cases know neither SQL nor HTTP, success is reported only on true postconditions, and concurrency/commits are verified with tests. This approach lets teams refactor one use case at a time, achieving **sufficient, measurable independence** without prematurely replacing frameworks or databases.
