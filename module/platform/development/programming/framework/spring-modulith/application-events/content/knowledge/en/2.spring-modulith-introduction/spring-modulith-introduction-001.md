# Goals of Spring Modulith

Spring Modulith is a toolkit for designing, verifying, documenting, testing, and operating **modular monolith Spring Boot applications**: a system deployed as a single application, yet internally divided into business modules with clear boundaries. The primary goal is to allow parts of the system to evolve relatively independently without prematurely taking on the deployment and operational overhead of multiple microservices.

In the context of learning **Spring Modulith Application Events**, this goal is also reflected in how modules exchange information: a module publishes business events, and interested modules handle them on their own, rather than all modules calling each other directly and knowing each other's implementation details.

## 1. Why Does a Spring Boot Application Need Module Boundaries?

A Spring Boot application can start out simple with a few `controller`, `service`, and `repository` packages. As business logic grows, organizing by technical layer easily scatters a single feature across many places; services call across one another and use each other's internal repositories and entities. Even though the application still runs in a single process, changing one feature can require modifying many others.

For example, an e-commerce system has three business capabilities:

- **Orders:** receives and confirms orders.
- **Inventory:** reserves or deducts stock quantities.
- **Billing:** creates payment collection requests.

If `OrderService` directly calls `InventoryRepository` and `BillingService` and updates the internal data of those modules, the order feature becomes coupled to how inventory and billing are implemented. Over time, business boundaries exist only as package names.

Spring Modulith aims for a structure organized by *business capability*. Each module owns its logic and data, exposing only the interface required by the rest of the application.

> **A modular monolith does not mean microservices.** Modules still belong to the same deployable application, usually run in the same process, and may share data infrastructure. Module boundaries are boundaries of source code organization and business interaction; they do not automatically create network isolation or independent databases.

## 2. Core Architectural Goals

| Goal | How Does Spring Modulith Help? | Expected Benefit |
| --- | --- | --- |
| **Organize the system by business domain** | Detects application modules from package structure, with optional metadata to declare modules | Developers know which part owns which capability |
| **Enforce boundaries** | Distinguishes published APIs from internal implementation and checks inter-module dependencies | Reduces cross-module access to implementation details |
| **Control dependencies** | Checks for dependency cycles and disallowed invocations | Changes in one module cause fewer cascading impacts |
| **Loosely coupled communication** | Leverages application events to describe what happened in the business domain | Event publishers do not need to know every consuming module |
| **Boundary-focused testing** | Supports bootstrapping and testing focused on a single application module | Detects boundary violations early; tests are faster and easier to understand |
| **Understand and observe the system** | Generates module relationship documentation and supports runtime interaction observability | Easier to evaluate current architecture and actual execution flows |

These goals reinforce one another. Splitting packages without checking dependencies makes boundaries easy to break. Publishing events without considering execution timing, failures, and retry capabilities only reduces source-code coupling, while business flows can still remain unreliable.

### 2.1. Modules Are Identified from Business Capabilities

With the common default structure, Spring Modulith treats direct subpackages under the Spring Boot application's root package as application modules. For example:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java          // Published API of the orders module
│   ├── OrderPlaced.java           // Event for other modules to consume
│   └── internal
│       └── OrderRepository.java   // Internal implementation
├── inventory
│   ├── InventoryEvents.java
│   └── internal
│       └── StockRepository.java
└── billing
    ├── BillingEvents.java
    └── internal
        └── PaymentRepository.java
```

In the default module detection approach, types in the root package `orders` form the module's API; subpackages such as `orders.internal` are considered internal unless explicitly exposed via a mechanism such as `@NamedInterface`. You can use `@ApplicationModule` to customize module declarations or allowed dependencies when truly needed.

The core principle is that **other modules only depend on the public contract of `orders`**, without directly importing `OrderRepository` or operating on the orders table as if it were their own data. This rule can be verified automatically rather than merely documented in design specs.

### 2.2. Verifying Architecture with Tests

Spring Modulith provides the `ApplicationModules` model to analyze the application and check architectural rules:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifyModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When executed, this check detects dependency cycles between modules or dependencies that violate published module APIs. If `inventory` directly references `orders.internal.OrderRepository`, the test flags the architectural violation so it can be fixed during development. Verification is based on how the application is structured and declared; it does not automatically catch every business issue or guarantee that every module split decision is optimal.

## 3. Goal of Communicating via Application Events

In the e-commerce example, after an order is recorded, both inventory and billing need to react. Direct calls force `orders` to know about `inventory` and `billing`:

```text
OrderService
  ├── calls InventoryService
  └── calls BillingService
```

With **application events**, the `orders` module simply publishes the `OrderPlaced` event representing a business fact. Consuming modules can handle it independently:

```mermaid
flowchart LR
    O[Orders] -->|publishes OrderPlaced| E((Application Event))
    E -->|listens| I[Inventory]
    E -->|listens| B[Billing]
```

This aims to reduce **call-direction dependencies**: `orders` does not need to import services or repositories from `inventory` or `billing`; receiving modules only need to know the published `OrderPlaced` contract. If a `notifications` module is added later, `orders` typically does not need to be modified just because another event consumer was introduced.

Events should express something **that has already happened**, such as `OrderPlaced`, rather than being named like a command such as `ProcessInventoryNow`. An event should carry the minimum information needed for consumers to process it; avoid embedding managed JPA entities or exposing internal data structures. When additional information is needed, the consuming module uses an appropriate public API or its own data.

### 3.1. Illustrating Publisher and Listener

The event contract is placed in the API package of the `orders` module:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

Inside `orders`, the publisher uses Spring Framework's `ApplicationEventPublisher`:

```java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void placeOrder(UUID orderId) {
        // Assumes the repository has saved the order within this transaction.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

A listener in the `inventory` module reacts after the order creation transaction commits successfully:

```java
package com.example.shop.inventory;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryEvents {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Handle stock reservation logic using event.orderId().
    }
}
```

`@ApplicationModuleListener` is a Spring Modulith convenience annotation that combines transactional event handling, asynchronous execution, and a dedicated transaction for the listener. In this illustration, the listener is triggered after the publisher's transaction commits, preventing the inventory module from reacting to an order that ultimately rolls back. An appropriate transaction management environment is required for these semantics to take effect.

**Important distinction:** `ApplicationEventPublisher.publishEvent(...)` by itself does not make all listeners run asynchronously or after commit. With a standard `@EventListener`, the default invocation mechanism is synchronous; it is the listener declaration and processing configuration that determine timing, transactions, and fault tolerance.

### 3.2. Reducing Coupling Does Not Mean Having No Contract

Event-based communication introduces a dependency on the **format and semantics of the event**. Therefore:

- The event must carry a clear business name and stable data, such as `orderId`.
- The publishing module defines precisely when the event is considered to have occurred.
- The consuming module defines how to handle duplicate events, delayed events, or transient failures.
- When an immediate result is required to decide whether an order should be allowed, a call through a module API may be more appropriate than a post-commit event.

For example, if inventory must be validated **before accepting an order**, the system needs to design an appropriate synchronous workflow or change the ordering flow to a pending state. A post-commit listener cannot cause an already-committed order placement transaction to roll back.

## 4. Reliability Goals for Event Delivery

Using `@ApplicationModuleListener` provides processing separation, but raises a question: what happens if the order transaction has already committed while inventory processing fails? A failed listener invocation can leave part of the work completed and the rest un-updated.

Spring Modulith provides the **Event Publication Registry** mechanism to track event publications to transactional event listeners. When integrated and configured with an appropriate storage mechanism, the registry records pending and completed publications, enabling detection and reprocessing of incomplete publications. Retry or resubmission capabilities must be configured, operated, and tested according to your version, storage infrastructure, and application policy.

```mermaid
sequenceDiagram
    participant O as Orders
    participant R as Publication Registry
    participant I as Inventory Listener
    O->>R: Record publication within transaction
    O-->>O: Commit order
    R-->>I: Deliver event after commit
    alt Processing succeeds
        I-->>R: Mark as completed
    else Listener fails
        Note over R,I: Publication incomplete; needs reprocessing mechanism
    end
```

The diagram illustrates the logical flow of a configured registry; it does not mean that merely adding the listener annotation automatically gives the application durable persistence and retries in every case.

The operational goal is **never silently losing track of in-progress cross-module work**. This does not mean *exactly-once* delivery is guaranteed. Listeners must be **idempotent**: if `OrderPlaced(orderId)` is received again, stock reservation must not happen twice. Business keys, unique constraints, or a processed-events table can support this rule. You should also monitor the number of incomplete publications, repeated failures, and processing latency.

## 5. Testing, Documentation, and Observability Goals

Module boundaries are useful when developers can see and verify them. Spring Modulith supports three complementary needs:

1. **Static verification:** `ApplicationModules.of(...).verify()` verifies dependency rules at the architectural level.
2. **Module-focused functional testing:** `@ApplicationModuleTest` allows focused initialization and testing of a single module along with its required dependencies; you can test event publishing and listener reactions in appropriate scenarios.
3. **Documentation and observability:** capabilities to generate architectural documentation, module relationships, and observe runtime interactions help the team understand how the system is actually wired together.

For the `OrderPlaced` scenario, you should distinguish testing levels:

| Test Type | What to Verify |
| --- | --- |
| Publisher unit test | Placing an order successfully publishes the expected `OrderPlaced` with the corresponding `orderId` |
| Module/transaction test | The post-commit listener does not execute business logic when the order placement transaction rolls back |
| Integration test | When the publication is processed successfully, inventory updates its state accurately |
| Failure/retry test | Processing failures leave a trace according to the configured registry mechanism; resending does not duplicate outcomes |
| Architecture test | The inventory module does not access `orders.internal`; module dependencies are valid |

In runtime observability, beyond logs and traces, business metrics such as event backlog, time from commit to processing, retry counts, and duplicate handling counts provide a basis for evaluating the system. Spring Modulith's observability support needs to be integrated with an appropriate monitoring infrastructure; the library does not replace application monitoring on its own.

## 6. When Are Spring Modulith's Goals Achieved?

You can use the following criteria to evaluate a modular monolith design before scaling the system:

| Assessment Question | Good Sign |
| --- | --- |
| How are modules divided? | By business capability such as `orders`, `inventory`, `billing` rather than solely by `service`/`repository` layers |
| Can internal implementations be changed? | Other modules only use published APIs or events without directly accessing `internal` classes |
| Are invalid dependencies prevented? | Architecture tests run in CI and catch boundary violations |
| Should the application flow be synchronous or asynchronous? | Decisions are based on consistency requirements, commit timing, and business responsiveness |
| What if a listener fails? | There is a policy for recording failures, retrying, handling duplicates, and monitoring publications |
| Can new team members understand the system? | Module documentation, event contracts, and tests illustrate the business flows |

Spring Modulith does not require every cross-module call to be converted into an event. Direct APIs remain appropriate for interactions needing an immediate result, while events fit notifications of an occurred change where multiple modules react independently. The choice must stem from business requirements and data consistency needs.

## 7. Connection to the Application Events Learning Path

For the `SPRING_MODULITH_APPLICATION_EVENTS` learning module, mastering the architectural goals in this lesson provides the foundation for diving into specific mechanisms:

1. Design event contracts and use publishers/listeners to reduce coupling between modules.
2. Choose how to listen in alignment with transactions, especially handling **after commit**.
3. Understand the Event Publication Registry and retry strategies when event delivery is incomplete.
4. Write tests for success, rollback, transient errors, and duplicate event handling.
5. Observe event publish/receive flows to identify bottlenecks and backlogged publications.

The key takeaway is that **Spring Modulith helps a Spring Boot application maintain verifiable business boundaries**. Application events are an important tool for those boundaries to communicate with one another; the reliability of event flows still requires careful transaction design, publication persistence, testing, and operations.
